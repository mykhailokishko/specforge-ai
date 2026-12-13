FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 5173
CMD ["sh", "-c", "sed -i 's/listen       80;/listen       5173;/' /etc/nginx/conf.d/default.conf && nginx -g 'daemon off;'"]
