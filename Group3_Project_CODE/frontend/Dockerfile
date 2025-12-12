FROM node:20-alpine
WORKDIR /usr/src/app
# Ensure dev dependencies are installed (vite)
ENV NODE_ENV=development
COPY package.json package-lock.json* pnpm-lock.yaml* yarn.lock* ./
RUN npm install --include=dev
COPY . .
EXPOSE 5173
# Install deps at runtime to populate the node_modules volume, then start dev server
CMD ["sh", "-c", "npm install --include=dev && npm run dev -- --host 0.0.0.0"]

