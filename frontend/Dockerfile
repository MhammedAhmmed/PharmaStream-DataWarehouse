FROM node:20-slim

WORKDIR /app

# Copy package configurations
COPY package.json package-lock.json* ./

# Install dependencies
RUN npm install

# Copy the rest of the frontend code
COPY . .

# Expose the requested port
EXPOSE 5175

# Run the Vite development server and expose it to the container network
CMD ["npm", "run", "dev", "--", "--host"]
