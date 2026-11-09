#!/usr/bin/env python3
import sys
import rclpy
from rclpy.node import Node
from std_msgs.msg import UInt8MultiArray
import time
import os


def wait_for_subscriber(pub, timeout=3.0):
    """Wait briefly for the C++ node to join the same ROS domain."""
    deadline = time.monotonic() + timeout
    while pub.get_subscription_count() == 0 and time.monotonic() < deadline:
        time.sleep(0.05)


def wait_for_flag(path, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not os.path.exists(path) and time.monotonic() < deadline:
        time.sleep(0.05)
    return os.path.exists(path)


def main(args=None):
    sys.stdout.reconfigure(line_buffering=True)

    rclpy.init(args=args)
    node = Node('proxy_node')
    pub = node.create_publisher(UInt8MultiArray, '/nav_cmd', 10)

    print("==================================================")
    print("  Industrial Robot Control Interface")
    print("  Objective: Move to Secret Vault (1337, 7331)!")
    print("  Send your Payload in HEX format below:")
    print("  you need learn sth about ROS2 meow~~")
    print("==================================================")

    # The node is started in parallel by start.sh, so wait for DDS discovery
    # instead of assuming a fixed one-second startup time.
    wait_for_subscriber(pub)

    try:
        line = sys.stdin.readline()
        if not line:
            print("[-] No input.")
            return
        hex_input = line.strip()
        if not hex_input:
            print("[-] Empty payload.")
            return

        payload_bytes = bytes.fromhex(hex_input)

        msg = UInt8MultiArray()
        # 直接塞原始字节，无任何编码转换
        msg.data = list(payload_bytes)

        pub.publish(msg)
        print("[+] Payload published to ROS2 network!")

        if wait_for_flag('/tmp/flag_output.txt'):
            with open('/tmp/flag_output.txt', 'r') as f:
                print("\n[!] Vault Unlocked! Flag:")
                print(f.read())
        else:
            print("\n[-] Invalid coordinates or magic number.")

    except Exception as e:
        print(f"[-] Error parsing payload: {e}")

    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
