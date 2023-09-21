import os


def islocked() -> bool:
    # 文件 .lock 存在就是 locked
    return os.path.exists(".lock")

def lock() -> None:
    # assert not locked()
    os.system("touch .lock")
  
def unlock() -> None:
    # assert locked()
    os.system("rm .lock")
