FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
RUN python -m pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 \
    && groupadd --system --gid 10001 powergrid \
    && useradd --system --uid 10001 --gid powergrid --home-dir /data powergrid \
    && install --directory --owner=powergrid --group=powergrid /data
COPY solver.py audit.py ./
COPY regulation_audit/check.py ./regulation_audit/
COPY system ./system
USER 10001:10001
VOLUME ["/data"]
EXPOSE 8765
ENTRYPOINT ["python", "system/server.py", "--host", "0.0.0.0", "--database", "/data/studies.sqlite3"]
