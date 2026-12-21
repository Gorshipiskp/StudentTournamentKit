FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 STUDIO_DATA=/var/lib/studio
WORKDIR /srv
COPY apps/studio/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && mkdir -p /var/lib/studio && chown 10001:10001 /var/lib/studio
COPY apps/studio/*.py apps/studio/
COPY apps/studio/web/ apps/studio/web/
USER 10001:10001
VOLUME ["/var/lib/studio"]
EXPOSE 8787
CMD ["python","-m","uvicorn","apps.studio.main:create_app","--factory","--host","0.0.0.0","--port","8787","--no-proxy-headers","--no-access-log"]
