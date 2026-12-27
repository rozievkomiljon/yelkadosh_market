FROM node:20-alpine AS build

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install --no-audit --no-fund

COPY . .

ARG VITE_API_BASE_URL=/api/v1
ARG VITE_BOT_USERNAME=yelkadosh_market_bot
ARG VITE_STORE_PHONE="+998 90 000 00 00"
ARG VITE_STORE_ADDRESS="Shahre Kord"
ARG VITE_STORE_HOURS="08:00–23:00"
ARG VITE_STORE_INSTAGRAM="@yelkadosh_market_"

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_BOT_USERNAME=$VITE_BOT_USERNAME
ENV VITE_STORE_PHONE=$VITE_STORE_PHONE
ENV VITE_STORE_ADDRESS=$VITE_STORE_ADDRESS
ENV VITE_STORE_HOURS=$VITE_STORE_HOURS
ENV VITE_STORE_INSTAGRAM=$VITE_STORE_INSTAGRAM

RUN npm run build

FROM nginx:1.27-alpine AS runtime

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
