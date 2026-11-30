FROM node:18.20.8-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN CYPRESS_INSTALL_BINARY=0 npm ci --no-audit --no-fund
COPY public/ public/
COPY src/ src/
COPY tsconfig.json .
ENV REACT_APP_BACKEND_URL=/api
RUN npm run build

FROM nginx:1.28.3-alpine
COPY --chmod=755 show-urls.sh /docker-entrypoint.d/40-show-urls.sh
COPY default.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build/ /usr/share/nginx/html/
