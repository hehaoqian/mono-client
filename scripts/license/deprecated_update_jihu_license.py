"""
(已弃用) 更新各个文件里的 Jihu 版权声明。

该脚本会遍历当前仓库下的所有文件，查找包含 Jihu 版权声明的行号。
如果发现有修改过的行号，会在版权声明的注释中添加这些行号。

使用方法：
    python deprecated_update_jihu_license.py

弃用原因：
    我们用了效率更高的多进程版本：scripts/license/update_jihu_license.py
    仍然保留当前脚本的原因是，在 CI 对比新旧两个脚本是否一致。
"""

import os
from typing import List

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
        old_git_blame_lines = self.git_blame_lines()
        new_git_blame_lines = []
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
        line_nums = self.git_blame_lines()

        line_nums_str = ""
        for i in range(0, len(line_nums), 10):
            line_nums_part = line_nums[i : i + 10]
            line_nums_str += (
                f"\n#     {' '.join(str(i) for i in line_nums_part)}"
            )

        return JIHU_COPYRIGHT_TEMPLATE.format(line_nums=line_nums_str)

    def execute_one_time(self) -> None:
        with open(self.file_path, "r") as f:
            lines = f.readlines()

        lines = self.remove_old_jihu_license_lines(lines)

        for i, line in enumerate(lines):
            if line.startswith(ANCHOR_LINE):
                lines.insert(i + 1, self.jihu_copyright_text())
                break

        with open(self.file_path, "w") as f:
            f.writelines(lines)

    @classmethod
    def remove_old_jihu_license_lines(self, lines: List[str]) -> List[str]:
        jihu_copywrite_lines = JIHU_COPYRIGHT_TEMPLATE.strip().split("\n")
        start_line = jihu_copywrite_lines[0]
        end_line = jihu_copywrite_lines[-1]

        start_line_index = -1
        end_line_index = -1

        for i, line in enumerate(lines):
            if line.startswith(start_line):
                start_line_index = i
            if line.startswith(end_line):
                end_line_index = i + 1
                break

        if start_line_index == -1 or end_line_index == -1:
            return lines

        return lines[:start_line_index] + lines[end_line_index + 1 :]


if __name__ == "__main__":
    all_files = Shell.run("git ls-files").split()
    files_count = len(all_files)

    for index, file_path in enumerate(all_files):
        if file_path in IGNORED_FILES:
            continue

        print(f"🤖️ Updating ({index + 1}/{files_count}) {file_path}...")
        SingleFileLicenseUpdator(file_path).execute()

    print("✅️ Updated line numbers in the license declaration.")
