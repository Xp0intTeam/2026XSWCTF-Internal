#!/bin/bash
export ROS_DOMAIN_ID=$((RANDOM % 100 + 1))
source /opt/ros/humble/setup.bash

# 确保清除旧 flag
rm -f /tmp/flag_output.txt

# 后台运行漏洞节点
/home/ctf/nav_node > /dev/null 2>&1 &
NODE_PID=$!

# 运行 Python 桥接器
cd /home/ctf
python3 proxy.py

# 清理后台进程
kill $NODE_PID