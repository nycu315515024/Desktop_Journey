"""Desktop Journey 的命令列啟動入口。"""

from desktop_pet.app import run


if __name__ == "__main__":
    # 將 QApplication 的退出碼交回作業系統，方便之後打包或除錯。
    raise SystemExit(run())
