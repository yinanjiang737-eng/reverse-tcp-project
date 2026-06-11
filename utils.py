import struct
import time
import random
import threading
from datetime import datetime

# ===================== 报文类型常量 =====================
# Type 字段用于区分四种报文
TYPE_INIT = 1     # Initialization
TYPE_AGREE = 2    # Agree
TYPE_REQ = 3      # ReverseRequest
TYPE_ANS = 4      # ReverseAnswer

# 日志锁，防止多线程服务器同时写日志导致内容混在一起
_log_lock = threading.Lock()


def get_timestamp():
    """获取高精度时间戳，用于日志记录"""
    return time.time()


def write_log(msg):
    """追加写入 run_log.txt 日志"""
    ts = get_timestamp()
    dt = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S.%f")
    line = f"[{ts:.6f}] [{dt}] {msg}\n"

    with _log_lock:
        with open("run_log.txt", "a", encoding="utf-8") as f:
            f.write(line)
        print(line.strip())


# ===================== 报文打包函数 =====================

def pack_init(n_blocks: int):
    """
    Initialization 报文:
    2 Bytes Type + 4 Bytes N

    Type = 1
    N 表示客户端将要发送的数据块总数
    """
    return struct.pack("!HI", TYPE_INIT, n_blocks)


def pack_agree():
    """
    Agree 报文:
    2 Bytes Type

    Type = 2
    表示服务器同意客户端开始发送 ReverseRequest
    """
    return struct.pack("!H", TYPE_AGREE)


def pack_req(data: bytes):
    """
    ReverseRequest 报文:
    2 Bytes Type + 4 Bytes Length + Data

    Type = 3
    Length 表示 Data 的字节长度
    Data 是当前要反转的数据块
    """
    length = len(data)
    return struct.pack("!HI", TYPE_REQ, length) + data


def pack_ans(rev_data: bytes):
    """
    ReverseAnswer 报文:
    2 Bytes Type + 4 Bytes Length + reverseData

    Type = 4
    Length 表示 reverseData 的字节长度
    reverseData 是服务器反转后的数据块
    """
    length = len(rev_data)
    return struct.pack("!HI", TYPE_ANS, length) + rev_data


# ===================== 报文解包函数 =====================

def read_exact(sock, size):
    """
    从 TCP socket 中精确读取 size 个字节。

    TCP 是字节流协议，可能出现半包或粘包。
    所以不能假设一次 recv 就能拿到完整报文。
    """
    buf = b""

    while len(buf) < size:
        chunk = sock.recv(size - len(buf))

        if not chunk:
            raise ConnectionError("连接断开")

        buf += chunk

    return buf


def unpack_packet(sock):
    """
    解析任意一种报文，返回:
    (pkt_type, payload)

    对不同 Type 的含义:
    TYPE_INIT  -> payload 是 N
    TYPE_AGREE -> payload 是 None
    TYPE_REQ   -> payload 是 Data
    TYPE_ANS   -> payload 是 reverseData
    """
    # 先读取 2 字节 Type
    type_buf = read_exact(sock, 2)
    pkt_type = struct.unpack("!H", type_buf)[0]

    if pkt_type == TYPE_INIT:
        # Initialization: 后面还有 4 字节 N
        n_buf = read_exact(sock, 4)
        n_blocks = struct.unpack("!I", n_buf)[0]
        return TYPE_INIT, n_blocks

    elif pkt_type == TYPE_AGREE:
        # Agree: 只有 Type，没有其他字段
        return TYPE_AGREE, None

    elif pkt_type == TYPE_REQ:
        # ReverseRequest: 4 字节 Length + Data
        len_buf = read_exact(sock, 4)
        data_len = struct.unpack("!I", len_buf)[0]
        data = read_exact(sock, data_len)
        return TYPE_REQ, data

    elif pkt_type == TYPE_ANS:
        # ReverseAnswer: 4 字节 Length + reverseData
        len_buf = read_exact(sock, 4)
        data_len = struct.unpack("!I", len_buf)[0]
        rev_data = read_exact(sock, data_len)
        return TYPE_ANS, rev_data

    else:
        raise ValueError(f"未知报文类型: {pkt_type}")


# ===================== 文件分块函数 =====================

def split_file(file_bytes: bytes, lmin: int, lmax: int, seed: int):
    """
    按照 seed 随机生成分块长度，返回块列表。

    规则:
    1. 每块长度随机落在 [Lmin, Lmax] 之间；
    2. 最后一块可以小于 Lmin；
    3. seed 相同，则随机生成的分块长度序列相同；
    4. seed 不同，则分块长度序列可能不同。

    例如:
    文件长度 45 Bytes, Lmin=5, Lmax=15, seed=123
    会先随机生成各块长度，再计算块数 N。
    """
    if lmin <= 0 or lmax <= 0:
        raise ValueError("Lmin 和 Lmax 必须是正整数")

    if lmin > lmax:
        raise ValueError("Lmin 不能大于 Lmax")

    rng = random.Random(seed)

    total_len = len(file_bytes)
    pos = 0
    chunks = []

    while pos < total_len:
        remain = total_len - pos

        # 如果剩余数据已经不超过 Lmax，就把剩余部分作为最后一块
        if remain <= lmax:
            chunks.append(file_bytes[pos:])
            break

        # 否则随机生成当前块长度
        chunk_len = rng.randint(lmin, lmax)
        chunk = file_bytes[pos:pos + chunk_len]
        chunks.append(chunk)
        pos += chunk_len

    return chunks


def get_chunk_info(chunks):
    """
    根据 chunks 计算每一块的:
    1. 块序号
    2. 起始字节下标，从 0 开始
    3. 起始字节位置，从 1 开始
    4. 块长度
    """
    info = []
    start = 0

    for index, chunk in enumerate(chunks, start=1):
        length = len(chunk)

        info.append({
            "index": index,
            "start_index_0": start,
            "start_pos_1": start + 1,
            "length": length
        })

        start += length

    return info