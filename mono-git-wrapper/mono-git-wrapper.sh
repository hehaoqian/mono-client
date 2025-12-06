#!/bin/bash

# mono-git-wrapper.sh

# mono仓库地址
MONO_REPO_URL="https://jihulab.com/gitlab-cn/mono-client"

# 获取mono info信息
get_mono_info_output() {
    if command -v mono &> /dev/null; then
        mono info 2>/dev/null
    else
        echo ""
    fi
}

# 检查是否在mono仓库中
is_mono_repo() {
    local mono_info=$(get_mono_info_output)
    [ -n "$mono_info" ]
}

# 使用git status检查当前是否在git仓库中
is_git_repo() {
    git status --porcelain >/dev/null 2>&1
    return $?
}

# 查找主仓库的.repo目录
find_repo_dir() {
    local current_dir="$PWD"
    
    while [ "$current_dir" != "/" ]; do
        if [ -d "$current_dir/.repo" ] && [ -d "$current_dir/.repo/manifests.git" ]; then
            echo "$current_dir/.repo"
            return 0
        fi
        current_dir=$(dirname "$current_dir")
    done
    
    return 1
}

# 解析manifest.xml文件，获取include的name属性
parse_manifest_include() {
    local manifest_file="$1"
    
    if [ ! -f "$manifest_file" ]; then
        return 1
    fi
    
    # 解析manifest.xml文件，查找include元素的name属性
    while IFS= read -r line; do
        # 匹配 <include name="filename.xml" /> 格式
        if [[ "$line" =~ \<include[[:space:]]+name=\"([^\"]+)\"[[:space:]]*/?\> ]]; then
            echo "${BASH_REMATCH[1]}"
            return 0
        # 匹配 <include name='filename.xml' /> 格式
        elif [[ "$line" =~ \<include[[:space:]]+name=\'([^\']+)\'[[:space:]]*/?\> ]]; then
            echo "${BASH_REMATCH[1]}"
            return 0
        fi
    done < "$manifest_file"
    
    return 1
}

# 获取当前manifest文件名
get_manifest_name() {
    local repo_dir="$1"
    
    if [ -z "$repo_dir" ]; then
        echo "未知"
        return
    fi
    
    local manifests_git_dir="$repo_dir/manifests.git"
    
    # 1. 检查主manifest.xml文件
    local main_manifest="$repo_dir/manifest.xml"
    if [ -f "$main_manifest" ]; then
        # 解析include获取真实manifest名称
        local include_name=$(parse_manifest_include "$main_manifest")
        if [ -n "$include_name" ]; then
            echo "$include_name"
            return
        fi
        echo "manifest.xml"
        return
    fi
    
    # 2. 检查.config文件中的设置
    if [ -f "$manifests_git_dir/config" ]; then
        local config_manifest=$(git --git-dir="$manifests_git_dir" config --get mono.manifest 2>/dev/null)
        if [ -n "$config_manifest" ]; then
            echo "$config_manifest"
            return
        fi
    fi
    
    # 3. 检查default.xml
    local default_manifest="$manifests_git_dir/default.xml"
    if [ -f "$default_manifest" ]; then
        # 解析include获取真实manifest名称
        local include_name=$(parse_manifest_include "$default_manifest")
        if [ -n "$include_name" ]; then
            echo "$include_name"
            return
        fi
        echo "default.xml"
        return
    fi
    
    # 4. 尝试从git日志中获取
    local manifest_info=$(git --git-dir="$manifests_git_dir" log -1 --pretty=format:%s 2>/dev/null)
    if [[ "$manifest_info" =~ [Mm]anifest[:\-]([^[:space:]]+) ]]; then
        echo "${BASH_REMATCH[1]}"
        return
    fi
    
    # 5. 尝试查找manifests目录下的任何xml文件
    local first_xml=$(find "$manifests_git_dir" -maxdepth 1 -name "*.xml" | head -1)
    if [ -n "$first_xml" ]; then
        echo $(basename "$first_xml")
        return
    fi
    
    echo "未知"
}

# 从mono info中解析mount path绝对路径
parse_mount_paths_from_mono_info() {
    local mono_info=$(get_mono_info_output)
    local mount_paths=()
    
    # 解析mono info输出，提取mount path
    while IFS= read -r line; do
        # 匹配包含mount path的行
        if [[ "$line" =~ [[:space:]]*Mount[[:space:]]path:[[:space:]]+([^[:space:]]+) ]]; then
            mount_path="${BASH_REMATCH[1]}"
            mount_paths+=("$mount_path")
        elif [[ "$line" =~ [[:space:]]*Path:[[:space:]]+([^[:space:]]+) ]] && [[ "$line" != *".repo"* ]]; then
            mount_path="${BASH_REMATCH[1]}"
            mount_paths+=("$mount_path")
        elif [[ "$line" =~ ^[[:space:]]*([/][^[:space:]]+)[[:space:]] ]]; then
            # 匹配以/开头的绝对路径
            mount_path="${BASH_REMATCH[1]}"
            mount_paths+=("$mount_path")
        fi
    done <<< "$mono_info"
    
    printf "%s\n" "${mount_paths[@]}"
}

# 从.git目录获取仓库信息
get_repo_info_from_git_dir() {
    local mount_path="$1"
    local git_dir="$mount_path/.git"
    
    if [ ! -d "$git_dir" ]; then
        echo "   ❌ 错误: 未找到.git目录: $git_dir"
        return 1
    fi
    
    # 获取仓库信息
    local remote_url=$(git --git-dir="$git_dir" config --get remote.origin.url 2>/dev/null || echo "无远程地址")
    local revision=$(git --git-dir="$git_dir" rev-parse HEAD 2>/dev/null || echo "无法获取版本")
    local branch=$(git --git-dir="$git_dir" symbolic-ref --short HEAD 2>/dev/null || echo "detached")
    local local_branches=$(git --git-dir="$git_dir" branch --list --format='%(refname:short)' 2>/dev/null | head -5 | tr '\n' ' ' || echo "无分支信息")
    
    # 显示仓库信息
    echo "   📍 Mount Path: $mount_path"
    echo "   🔖 当前版本: $revision"
    echo "   🌿 当前分支: $branch"
    echo "   📋 本地分支: $local_branches"
    echo "   🌐 远程地址: $remote_url"
}

# 显示关联仓库的详细信息（从mount path获取）
show_associated_repos_from_mount_paths() {
    local mount_paths=($(parse_mount_paths_from_mono_info))
    
    if [ ${#mount_paths[@]} -eq 0 ]; then
        echo "未从mono info中解析到mount path信息"
        return
    fi
    
    echo "关联仓库信息:"
    echo "================================================================================"
    
    local valid_count=0
    for mount_path in "${mount_paths[@]}"; do
        # 检查mount path是否存在
        if [ ! -d "$mount_path" ]; then
            echo "❌ Mount Path不存在: $mount_path"
            continue
        fi
        
        # 检查是否为git仓库
        if [ ! -d "$mount_path/.git" ]; then
            echo "❌ 非Git仓库: $mount_path"
            continue
        fi
        
        valid_count=$((valid_count + 1))
        
        # 获取项目名称
        local project_name=$(basename "$mount_path")
        echo "📦 项目: $project_name"
        
        # 从.git目录获取仓库信息
        get_repo_info_from_git_dir "$mount_path"
        
        echo "   -----------------------------------------------------------------------------"
    done
    
    if [ $valid_count -eq 0 ]; then
        echo "⚠️  未找到有效的Git仓库"
    fi
}

# 显示当前仓库信息（使用git命令确保在多级目录下也能正确工作）
show_current_repo_info() {
    if is_git_repo; then
        # 获取git根目录
        local git_root=$(git rev-parse --show-toplevel 2>/dev/null)
        local current_dir=$(pwd)
        
        echo "📁 当前目录: $current_dir"
        if [ -n "$git_root" ] && [ "$git_root" != "$current_dir" ]; then
            echo "📁 Git根目录: $git_root"
        fi
        
        echo "📁 远程地址: $(git config --get remote.origin.url 2>/dev/null || echo '无远程地址')"
        echo "🔖 当前版本: $(git rev-parse HEAD 2>/dev/null || echo '无法获取版本')"
        echo "🌿 当前分支: $(git symbolic-ref --short HEAD 2>/dev/null || echo 'detached')"
        
        # 只在git根目录显示本地分支，避免在多级目录下输出过多信息
        if [ -z "$git_root" ] || [ "$git_root" = "$current_dir" ]; then
            echo "📋 本地分支: $(git branch --list --format='%(refname:short)' 2>/dev/null | head -5 | tr '\n' ' ' || echo '无分支信息')"
        fi
    else
        echo "❌ 当前不在Git仓库中"
    fi
}

# 显示主仓库信息（包括manifest文件名）
show_main_repo_info() {
    local repo_dir=$(find_repo_dir)
    
    if [ -n "$repo_dir" ]; then
        local manifest_name=$(get_manifest_name "$repo_dir")
        
        echo "🏠 主仓库地址: $(git --git-dir="$repo_dir/manifests.git" config --get remote.origin.url 2>/dev/null || echo '未设置远程')"
        echo "📄 Manifest文件: $manifest_name"
        echo "🔖 主仓库版本: $(git --git-dir="$repo_dir/manifests.git" rev-parse HEAD 2>/dev/null || echo '无法获取版本')"
        echo "🌿 主仓库分支: $(git --git-dir="$repo_dir/manifests.git" symbolic-ref --short HEAD 2>/dev/null || echo 'detached')"
    else
        echo "🏠 主仓库: 未找到.repo目录"
    fi
}

# 显示MONO仓库信息
show_mono_info() {
    echo "🌳 MONO 仓库信息"
    echo "========================"
    
    # 显示当前仓库信息
    show_current_repo_info
    echo ""
    
    # 显示主仓库信息
    show_main_repo_info
    echo ""
    
    # 显示关联仓库详细信息（从mount path获取）
    show_associated_repos_from_mount_paths
}

# 获取git命令对应的mono命令推荐
get_mono_command_recommendation() {
    local git_command="$1"
    local git_args="${*:2}"
    
    # 提取基础命令（去除参数）
    local base_command=$(echo "$git_command" | awk '{print $1}')
    
    case "$base_command" in
        "branch")
            if [[ "$git_args" =~ -D ]] || [[ "$git_args" =~ --delete ]]; then
                echo "💡 推荐使用 mono abandon 永久删除开发分支"
                echo "   功能: 永久删除一个开发中的特性分支（在所有子项目中删除对应分支）"
                echo "   用法: mono abandon BRANCH_NAME"
                echo "   对应 Git: git branch -D <branch-name>"
                echo "   详见: mono help abandon"
            else
                echo "💡 推荐使用 mono branch 查看主题分支"
                echo "   功能: 显示当前所有的特性分支（汇总所有子项目中的分支状态）"
                echo "   用法: mono branch"
                echo "   对应 Git: git branch"
                echo "   详见: mono help branch"
            fi
            ;;
        "checkout")
            echo "💡 推荐使用 mono checkout 检出开发分支"
            echo "   功能: 切换到指定的特性分支（在所有子项目中执行切换操作）"
            echo "   用法: mono checkout BRANCH_NAME"
            echo "   对应 Git: git checkout <branch-name>"
            echo "   详见: mono help checkout"
            ;;
        "diff")
            echo "💡 推荐使用 mono diff 查看更改"
            echo "   功能: 显示当前工作目录与最新提交之间的差异（跨所有子项目汇总）"
            echo "   用法: mono diff"
            echo "   对应 Git: git diff"
            echo "   详见: mono help diff"
            ;;
        "grep")
            echo "💡 推荐使用 mono grep 搜索内容"
            echo "   功能: 在所有子项目中搜索匹配指定模式的内容"
            echo "   用法: mono grep PATTERN"
            echo "   对应 Git: git grep"
            echo "   详见: mono help grep"
            ;;
        "status")
            echo "💡 推荐使用 mono status 查看工作树状态"
            echo "   功能: 显示当前工作目录的状态（包括所有子项目的状态汇总）"
            echo "   用法: mono status"
            echo "   对应 Git: git status"
            echo "   详见: mono help status"
            ;;
        "rebase")
            echo "💡 推荐使用 mono rebase 重定基底"
            echo "   功能: 将当前特性分支基于上游分支进行变基（在所有子项目中执行变基操作）"
            echo "   用法: mono rebase"
            echo "   对应 Git: git rebase <upstream>"
            echo "   详见: mono help rebase"
            ;;
        "add"|"stage")
            echo "💡 推荐使用 mono stage 暂存文件"
            echo "   功能: 将文件添加到暂存区（支持跨子项目操作）"
            echo "   用法: mono stage FILE..."
            echo "   对应 Git: git add <file>"
            echo "   详见: mono help stage"
            ;;
        "push")
            echo "💡 推荐使用 mono upload 上传代码审查"
            echo "   功能: 将当前更改上传到代码评审系统"
            echo "   用法: mono upload"
            echo "   对应 Git: git push"
            echo "   详见: mono help upload"
            ;;
        "pull"|"fetch")
            if [[ "$git_args" =~ --all ]] || [[ "$git_args" =~ --rebase ]]; then
                echo "💡 推荐使用 mono sync 同步工作区"
                echo "   功能: 同步工作区到最新版本（在所有子项目中执行拉取或重置操作）"
                echo "   用法: mono sync"
                echo "   对应 Git: git pull / git fetch + git reset"
                echo "   详见: mono help sync"
            else
                echo "💡 推荐使用 mono smartsync 智能同步"
                echo "   功能: 智能同步工作区到最新的'已知良好'版本"
                echo "   用法: mono smartsync"
                echo "   对应 Git: git fetch + git checkout"
                echo "   详见: mono help smartsync"
            fi
            ;;
        "log")
            if [[ "$git_args" =~ --oneline ]] || [[ "$git_args" =~ --graph ]]; then
                echo "💡 推荐使用 mono info 查看分支信息"
                echo "   功能: 显示当前清单分支、当前分支或未合并分支的信息"
                echo "   用法: mono info"
                echo "   对应 Git: git status + git branch -v + git log --oneline"
                echo "   详见: mono help info"
            else
                return 1
            fi
            ;;
        "clone")
            echo "💡 推荐使用 mono init 初始化mono客户端"
            echo "   功能: 初始化一个mono客户端checkout（克隆主仓库和配置子模块）"
            echo "   用法: mono init"
            echo "   对应 Git: git clone + 初始化清单配置"
            echo "   详见: mono help init"
            ;;
        "merge")
            if [[ "$git_args" =~ --no-ff ]] || [[ "$git_args" =~ --ff-only ]]; then
                echo "💡 推荐使用 mono overview 查看未合并分支概览"
                echo "   功能: 显示所有子项目中未合并到当前分支的特性分支概览"
                echo "   用法: mono overview"
                echo "   对应 Git: git branch --no-merged"
                echo "   详见: mono help overview"
            else
                return 1
            fi
            ;;
        "clean"|"reset")
            if [[ "$git_args" =~ --hard ]] || [[ "$git_args" =~ -f ]]; then
                echo "💡 推荐使用 mono prune 清理已合并分支"
                echo "   功能: 删除所有子项目中已经合并到当前分支的特性分支"
                echo "   用法: mono prune"
                echo "   对应 Git: git branch -d <branch-name>"
                echo "   详见: mono help prune"
            else
                return 1
            fi
            ;;
        "init")
            echo "💡 推荐使用 mono init 初始化mono工作区"
            echo "   功能: 在当前目录初始化mono客户端检出"
            echo "   用法: mono init"
            echo "   对应 Git: git init + 清单配置"
            echo "   详见: mono help init"
            ;;
        *)
            # 没有对应的mono命令推荐
            return 1
            ;;
    esac
    
    return 0
}

# 主函数
main() {
    # 获取实际要执行的命令
    local actual_command="git"  # 默认使用git
    
    # 检查是通过别名还是符号链接调用
    if [[ "$0" =~ /mono$ ]] || [[ "$0" =~ mono-git-wrapper.sh[[:space:]]+mono ]]; then
        actual_command="mono"
    elif [[ "$0" =~ /git$ ]] || [[ "$0" =~ mono-git-wrapper.sh[[:space:]]+git ]]; then
        actual_command="git"
    fi
    
    # 处理参数：如果第一个参数是git或mono，则使用它作为实际命令
    if [ "$1" = "git" ] || [ "$1" = "mono" ]; then
        actual_command="$1"
        shift
    fi
    
    local original_args=("$@")
    local git_command="$1"
    
    if is_mono_repo; then
        # 显示MONO仓库信息
        show_mono_info
        
        echo "========================"
        echo "执行命令: $actual_command ${original_args[@]}"
        echo "========================"
    fi
    
    # 执行实际的命令
    if [ "$actual_command" = "git" ]; then
        # 执行git命令
        command git "${original_args[@]}"
        local exit_code=$?
        
        # 执行完成后检查是否有对应的mono命令推荐
        if [ $exit_code -eq 0 ] && is_mono_repo; then
            echo ""
            # 获取git命令对应的mono推荐
            if get_mono_command_recommendation "$git_command"; then
                echo ""
                echo "🌐 mono仓库: $MONO_REPO_URL"
            fi
        fi
        
        return $exit_code
        
    elif [ "$actual_command" = "mono" ]; then
        # 执行mono命令
        command mono "${original_args[@]}"
    else
        # 默认执行git命令
        command git "${original_args[@]}"
    fi
}

# 执行主函数
main "$@"

