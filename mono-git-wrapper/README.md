**主要特性**  
1. 完整的MONO仓库信息显示：包括当前仓库、主仓库和关联仓库的详细信息
2. 智能命令识别：正确识别git和mono命令
3. mono命令推荐：根据git命令推荐相应的mono命令，包含详细的功能说明和帮助信息
4. manifest文件解析：自动解析manifest.xml文件中的include信息
5. 错误处理：完善的错误处理和降级方案
6. 多级目录支持：在git仓库的任何子目录下都能正确工作

这个脚本现在能够提供完整的mono仓库管理功能，并在执行git命令后智能推荐相应的mono命令。

**安装方法**
```shell
# 在 ~/.bashrc 或 ~/.zshrc 中添加
echo 'alias git="~/bin/mono-git-wrapper.sh git"' >> ~/.bashrc
echo 'alias mono="~/bin/mono-git-wrapper.sh mono"' >> ~/.bashrc
source ~/.bashrc
```

**使用体验预览**
见“mono-tools.gif”