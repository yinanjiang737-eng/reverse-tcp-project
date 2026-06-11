import socket
import sys

import time
from utils import *


def main():
    """
    客户端启动参数:

    python reversetcpclient.py <serverIP> <serverPort> <Lmin> <Lmax> <chunk_seed> <input_file>

    例如:

    python reversetcpclient.py 127.0.0.1 8888 5 15 123 test.txt
    """

    if len(sys.argv) != 7:
        print("用法:")
        print("python reversetcpclient.py <serverIP> <serverPort> <Lmin> <Lmax> <chunk_seed> <input_file>")
        print("示例:")
        print("python reversetcpclient.py 127.0.0.1 8888 5 15 123 test.txt")
        sys.exit(1)

    # ===================== 1. 读取命令行参数 =====================
    server_ip = sys.argv[1]
    server_port = int(sys.argv[2])
    lmin = int(sys.argv[3])
    lmax = int(sys.argv[4])
    chunk_seed = int(sys.argv[5])
    input_file = sys.argv[6]

    # ===================== 2. 读取输入文件 =====================
    # 课程题目通常按英文文本处理，所以这里使用 ascii。
    with open(input_file, "r", encoding="ascii") as f:
        raw_text = f.read()

    raw_bytes = raw_text.encode("ascii")

    # ===================== 3. 发送前先随机分块 =====================
    # 注意:
    # 必须先分块，得到块数 N，
    # 然后才能发送 Initialization 报文。
    chunks = split_file(raw_bytes, lmin, lmax, chunk_seed)
    n_blocks = len(chunks)
    chunk_info = get_chunk_info(chunks)

    # ===================== 4. 输出验收需要的分块信息 =====================
    print("\n========== 文件与分块参数 ==========")
    print(f"文件名: {input_file}")
    print(f"文件内容:")
    print(raw_text)
    print("-----------------------------------")
    print(f"文件总长度: {len(raw_bytes)} Bytes")
    print(f"Lmin: {lmin}")
    print(f"Lmax: {lmax}")
    print(f"chunk_seed: {chunk_seed}")
    print(f"块数 N: {n_blocks}")

    lengths = [len(chunk) for chunk in chunks]
    print(f"随机生成的各块长度: {lengths}")

    if n_blocks >= 1:
        print(f"第 1 块长度: {lengths[0]} Bytes")

    if n_blocks >= 2:
        print(f"第 2 块长度: {lengths[1]} Bytes")

    if n_blocks >= 3:
        third_start_0 = chunk_info[2]["start_index_0"]
        third_start_1 = chunk_info[2]["start_pos_1"]
        print(f"第 3 块起始字节下标: {third_start_0}，即从 1 开始数的第 {third_start_1} 个字节")
    else:
        print("不足 3 块，因此没有第 3 块起始字节")

    print("\n========== 每一块的详细信息 ==========")
    for item in chunk_info:
        idx = item["index"]
        start0 = item["start_index_0"]
        start1 = item["start_pos_1"]
        length = item["length"]

        print(f"第 {idx} 块: 起始下标={start0}, 从1开始的位置={start1}, 长度={length} Bytes")

    print("=====================================\n")

    write_log(f"读取输入文件 {input_file}，总字节数={len(raw_bytes)}")
    write_log(f"分块完成，N={n_blocks}, Lmin={lmin}, Lmax={lmax}, chunk_seed={chunk_seed}")
    write_log(f"各块长度: {lengths}")

    # ===================== 5. 连接服务器 =====================
    client_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_sock.connect((server_ip, server_port))

    write_log(f"连接服务端 {server_ip}:{server_port} 成功")

    try:
        # ===================== 6. 发送 Initialization 报文 =====================
        init_pkt = pack_init(n_blocks)
        client_sock.sendall(init_pkt)

        write_log(f"发送 Initialization 报文，N={n_blocks}")

        # ===================== 7. 接收 Agree 报文 =====================
        pkt_type, _ = unpack_packet(client_sock)

        if pkt_type != TYPE_AGREE:
            raise ValueError("没有收到服务器的 Agree 报文")

        write_log("收到 Agree 报文，可以开始发送 ReverseRequest")

        # 用于保存完整反转结果
        full_reversed = b""

        # ===================== 8. 逐块发送 ReverseRequest =====================
        for idx, block_data in enumerate(chunks, start=1):
            req_pkt = pack_req(block_data)
            client_sock.sendall(req_pkt)

            write_log(f"发送第 {idx} 块 ReverseRequest，Length={len(block_data)} Bytes")

            # ===================== 9. 接收 ReverseAnswer =====================
            pkt_type, rev_block = unpack_packet(client_sock)

            if pkt_type != TYPE_ANS:
                raise ValueError(f"第 {idx} 块没有收到 ReverseAnswer 报文")

            write_log(f"收到第 {idx} 块 ReverseAnswer，Length={len(rev_block)} Bytes")

            # 题目要求:
            # 每次收到 reverseAnswer 报文后，在命令行打印
            # “第 x 块：反转的文本”
            rev_text = rev_block.decode("ascii")
            print(f"第 {idx} 块: 反转的文本: {rev_text}")

            # 关键:
            # 服务器只反转了每一块内部的内容。
            # 要得到整个文件的完整反转，
            # 客户端还需要把后收到的块放到前面。
            full_reversed = rev_block + full_reversed

        # ===================== 10. 输出完整反转文件 =====================
        output_file = "reversed_out.txt"

        with open(output_file, "w", encoding="ascii") as f:
            f.write(full_reversed.decode("ascii"))

        write_log(f"完整反转文件输出至 {output_file}")
        print(f"\n完整反转结果已保存至 {output_file}")

    except Exception as e:
        write_log(f"客户端异常: {e}")


    finally:

        print("客户端暂停30秒，方便观察多个客户端实例...")

        time.sleep(30)

        client_sock.close()

        write_log("客户端连接关闭")


if __name__ == "__main__":
    main()

