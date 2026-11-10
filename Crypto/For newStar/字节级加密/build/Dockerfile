FROM ghcr.io/gzctf/challenge-base/flask:alpine

RUN pip install --no-cache-dir gmssl
COPY --chown=ctf --chmod=555 src/init.sh /init.sh
WORKDIR /home/ctf
COPY --chown=ctf --chmod=744 src/chall.py chall.py
COPY --chown=ctf --chmod=744 src/app.py app.py
COPY --chown=ctf --chmod=444 src/a_practical_tutorial_in_English.md a_practical_tutorial_in_English.md
USER ctf
CMD ["/init.sh"]
EXPOSE 8000
