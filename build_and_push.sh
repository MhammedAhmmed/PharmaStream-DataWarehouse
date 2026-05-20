cd /home/mahmoud/Downloads/PharmaStream-DataWarehouse-auth-analytics_merged/auth_analytics_merge/authorization-service
docker build -t mahmoudabdelghany015/authorization-service:latest .
docker push mahmoudabdelghany015/authorization-service:latest


cd /home/mahmoud/Downloads/PharmaStream-DataWarehouse-auth-analytics_merged/auth_analytics_merge/realtime-analytics
docker build -t mahmoudabdelghany015/analytics-service:latest .
docker push mahmoudabdelghany015/analytics-service:latest