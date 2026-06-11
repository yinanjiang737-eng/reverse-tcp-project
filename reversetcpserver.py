import socket
import threading
from utils import *
import time

def handle_client(conn: socket.socket, addr):
    """
    每个客户端连接由一个单独线程处理。
    因此服务器可以同时处理 2 个及以上 client 的请求。
    """
    write_log(f"新客户端连接: {addr}")

    try:
        # ===================== 1. 接收 Initialization =====================
        pkt_type, n_blocks = unpack_packet(conn)

        if pkt_type != TYPE_INIT:
            write_log(f"[{addr}] 首报文不是 Initialization，断开连接")
            return

        write_log(f"[{addr}] 收到 Initialization 报文，客户端将发送 N={n_blocks} 块")

        # ===================== 2. 回复 Agree =====================
        agree_pkt = pack_agree()
        conn.sendall(agree_pkt)
        write_log(f"[{addr}] 已发送 Agree 报文")

        # ===================== 3. 循环接收 ReverseRequest =====================
        for idx in range(1, n_blocks + 1):
            pkt_type, data = unpack_packet(conn)

            if pkt_type != TYPE_REQ:
                write_log(f"[{addr}] 第 {idx} 个数据报文不是 ReverseRequest，断开连接")
                return

            write_log(f"[{addr}] 收到第 {idx} 块 ReverseRequest，Length={len(data)} Bytes")

            # 对当前数据块进行反转
            rev_data = data[::-1]
            time.sleep(10)
            # ===================== 4. 返回 ReverseAnswer =====================
            ans_pkt = pack_ans(rev_data)
            conn.sendall(ans_pkt)

            write_log(f"[{addr}] 已发送第 {idx} 块 ReverseAnswer，Length={len(rev_data)} Bytes")

        write_log(f"[{addr}] 全部 {n_blocks} 块处理完成")

    except Exception as e:
        write_log(f"[{addr}] 处理异常: {e}")

    finally:
        conn.close()
        write_log(f"[{addr}] 连接关闭")


def main():
    import sys

    # serverPort 可以从命令行指定
    # 例如: python reversetcpserver.py 8888
    if len(sys.argv) >= 2:
        port = int(sys.argv[1])
    else:
        port = 8888

    # 启动服务器时清空旧日志
    open("run_log.txt", "w", encoding="utf-8").close()

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # 允许服务器短时间内重复绑定同一端口
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    server_sock.bind(("0.0.0.0", port))
    server_sock.listen(128)

    write_log(f"服务端启动，监听 0.0.0.0:{port}，支持多客户端并发")

    while True:
        conn, addr = server_sock.accept()

        # 每个客户端使用一个独立线程处理
        t = threading.Thread(target=handle_client, args=(conn, addr))
        t.daemon = True
        t.start()

        write_log(f"当前活跃客户端线程数: {threading.active_count() - 1}")


if __name__ == "__main__":
    main()