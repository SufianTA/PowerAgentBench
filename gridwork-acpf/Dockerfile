FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /opt/gridwork
RUN python -m pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 powerio==0.12.5
COPY solver.py audit.py run.py powerio_input.py compare.py ./
USER 65532:65532
ENTRYPOINT ["python", "/opt/gridwork/run.py"]
CMD ["-"]
