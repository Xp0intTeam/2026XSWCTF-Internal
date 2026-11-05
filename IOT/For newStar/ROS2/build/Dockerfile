# 1. 使用基础镜像（ROS2 Humble Core）
FROM ros:humble-ros-core-jammy


RUN apt-get update --fix-missing && \
    apt-get install -y socat python3 dos2unix && \
    rm -rf /var/lib/apt/lists/*
# 3. 创建低权限的 ctf 用户
RUN useradd -m -s /bin/bash ctf
WORKDIR /home/ctf

# 4. 拷贝所有必需的文件
COPY src/nav_node /home/ctf/
COPY src/start.sh /home/ctf/
COPY src/proxy.py /home/ctf/
COPY src/entrypoint.sh /entrypoint.sh

# ==============================================================================
# 5. 【核心修复区】：抹除 Windows 换行符，并一键配置好所有权限，放弃 SUID 提权
# ==============================================================================

# a) 用 sed 删除所有脚本里可能存在的 Windows \r 回车符，防止 bash 报错崩溃
RUN sed -i 's/\r$//' /entrypoint.sh /home/ctf/start.sh /home/ctf/proxy.py

# b) 给脚本和节点赋予普通的 755 执行权限（不需要 4755 的 SUID，防止破坏动态库加载）
RUN chmod 755 /entrypoint.sh /home/ctf/start.sh /home/ctf/proxy.py /home/ctf/nav_node

# c) 修复文件的属组
RUN chown -R ctf:ctf /home/ctf && \
    chown root:root /entrypoint.sh

# 6. 暴露 socat 监听的端口
EXPOSE 9999

# 7. 容器启动时必须是 root，去执行 entrypoint.sh 抓取动态 Flag
USER root
CMD ["/entrypoint.sh"]
