"""
更新各个文件里的 Jihu 版权声明。

该脚本会遍历当前仓库下的所有文件，查找包含 Jihu 版权声明的行号。
如果发现有修改过的行号，会在版权声明的注释中添加这些行号。

使用方法：
    python update_jihu_license.py
"""

import os
from typing import List, Tuple
from multiprocessing import Pool, cpu_count
from functools import partial

JIHU_CONTRIBUTORS = (
    "1551755561@qq.com",
    "not.committed.yet",
    "@jihulab",
    "@gitlab.cn",
)
JIHU_COPYRIGHT_TEMPLATE = """
# This file has been modified by Jihu GitLab.
# These modified lines (line number) are:
#{line_nums}
#
# These modified lines apply to the `JIHU_LICENSE` file in the current repository.
"""
ANCHOR_LINE = "# limitations under the License."
IGNORED_FILES = ("scripts/license/update_jihu_license.py", "scripts/license/deprecated_update_jihu_license.py")


class Shell:
    @classmethod
    def run(cls, cmd: str) -> str:
        return os.popen(cmd).read()


class SingleFileLicenseUpdator:
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path

    def execute(self) -> None:
        # NOTE: 在插入 Jihu copywrite 的注释后，原来代码的行数会发生变化，
        #       因此需要多次执行，直到 git blame 的结果不再变化为止。
        old_git_blame_lines: List[int] = self.git_blame_lines()
        new_git_blame_lines: List[int] = []
        while old_git_blame_lines != new_git_blame_lines:
            old_git_blame_lines = new_git_blame_lines
            self.execute_one_time()
            new_git_blame_lines = self.git_blame_lines()

    def git_blame_lines(self) -> List[int]:
        lines: List[int] = []

        for email in JIHU_CONTRIBUTORS:
            cmd = f"git blame -e {self.file_path} | grep -n '{email}' | cut -d: -f1"
            lines += [int(i) for i in Shell.run(cmd).split()]

        return sorted(set(lines))

    def jihu_copyright_text(self) -> str:
        line_nums: List[int] = self.git_blame_lines()

        line_nums_str: str = ""
        for i in range(0, len(line_nums), 10):
            line_nums_part: List[int] = line_nums[i : i + 10]
            line_nums_str += (
                f"\n#     {' '.join(str(i) for i in line_nums_part)}"
            )

        return JIHU_COPYRIGHT_TEMPLATE.format(line_nums=line_nums_str)

    def execute_one_time(self) -> None:
        with open(self.file_path, "r") as f:
            lines: List[str] = f.readlines()

        lines = self.remove_old_jihu_license_lines(lines)

        for i, line in enumerate(lines):
            if line.startswith(ANCHOR_LINE):
                lines.insert(i + 1, self.jihu_copyright_text())
                break

        with open(self.file_path, "w") as f:
            f.writelines(lines)

    @classmethod
    def remove_old_jihu_license_lines(cls, lines: List[str]) -> List[str]:
        jihu_copywrite_lines: List[str] = JIHU_COPYRIGHT_TEMPLATE.strip().split("\n")
        start_line: str = jihu_copywrite_lines[0]
        end_line: str = jihu_copywrite_lines[-1]

        start_line_index: int = -1
        end_line_index: int = -1

        for i, line in enumerate(lines):
            if line.startswith(start_line):
                start_line_index = i
            if line.startswith(end_line):
                end_line_index = i + 1
                break

        if start_line_index == -1 or end_line_index == -1:
            return lines

        return lines[:start_line_index] + lines[end_line_index + 1 :]


def process_file(file_info: Tuple[int, str, int]) -> str:
    """处理单个文件的函数，用于多进程调用"""
    index, file_path, files_count = file_info
    if file_path in IGNORED_FILES:
        return f"⏭️ Skipped ({index + 1}/{files_count}) {file_path} (ignored)"
    
    try:
        print(f"🤖️ Updating ({index + 1}/{files_count}) {file_path}...")
        SingleFileLicenseUpdator(file_path).execute()
        return f"✅ Updated ({index + 1}/{files_count}) {file_path}"
    except Exception as e:
        return f"❌ Error ({index + 1}/{files_count}) {file_path}: {str(e)}"


if __name__ == "__main__":
    all_files: List[str] = Shell.run("git ls-files").split()
    files_count: int = len(all_files)
    
    # 过滤掉忽略的文件
    valid_files: List[Tuple[int, str, int]] = [(i, file_path, files_count) for i, file_path in enumerate(all_files) if file_path not in IGNORED_FILES]
    
    if not valid_files:
        print("📝 No files to process.")
    else:
        # 使用CPU核心数作为进程数，但最多不超过文件数
        num_processes: int = min(cpu_count(), len(valid_files))
        print(f"🚀 Starting processing with {num_processes} processes...")
        
        # 使用多进程池处理文件
        with Pool(processes=num_processes) as pool:
            results: List[str] = pool.map(process_file, valid_files)
        
        # 输出结果统计
        success_count: int = sum(1 for result in results if "✅" in result)
        error_count: int = sum(1 for result in results if "❌" in result)
        
        print(f"\n📊 Processing completed:")
        print(f"   ✅ Successfully updated: {success_count} files")
        if error_count > 0:
            print(f"   ❌ Errors encountered: {error_count} files")
            # 显示错误详情
            for result in results:
                if "❌" in result:
                    print(f"      {result}")
        
        print("\n🎉 Updated line numbers in the license declaration")
