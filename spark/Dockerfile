FROM apache/spark:3.5.4-python3

USER root

ARG MAVEN=https://repo1.maven.org/maven2
RUN set -e; cd /opt/spark/jars; \
    for path in \
        org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.4/spark-sql-kafka-0-10_2.12-3.5.4.jar \
        org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.4/spark-token-provider-kafka-0-10_2.12-3.5.4.jar \
        org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar \
        org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar \
        org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar \
        com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar; \
    do \
        for attempt in 1 2 3 4 5 6 7 8; do \
            curl -fsSL -C - -O "${MAVEN}/${path}" && break; \
            [ "$attempt" = 8 ] && exit 1; \
            sleep 3; \
        done; \
    done

COPY requirements.txt /opt/stocxview/requirements.txt
RUN pip3 install --no-cache-dir -r /opt/stocxview/requirements.txt

COPY sentiment_utils.py stream_processor.py /opt/stocxview/
RUN chown -R spark:spark /opt/stocxview

USER spark
ENV TZ=UTC \
    PYTHONUNBUFFERED=1
WORKDIR /opt/stocxview

CMD ["/opt/spark/bin/spark-submit", "--master", "local[*]", "--conf", "spark.driver.memory=1g", "/opt/stocxview/stream_processor.py"]
