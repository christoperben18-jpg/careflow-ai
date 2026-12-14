FROM node:22.16.0-alpine
WORKDIR /web
ENV API_ORIGIN=http://api:8000
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json .
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm run typecheck
USER node
CMD ["node","node_modules/next/dist/bin/next","start","-H","0.0.0.0"]
