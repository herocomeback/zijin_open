FROM docker.1ms.run/library/node:20-alpine

WORKDIR /app

ARG NPM_REGISTRY=https://registry.npmmirror.com
ENV NPM_CONFIG_REGISTRY=${NPM_REGISTRY}

COPY package.json package-lock.json* ./

RUN npm config set registry ${NPM_REGISTRY} \
    && npm install

COPY . .

RUN npm run build

EXPOSE 3000

CMD ["npm", "start"]
