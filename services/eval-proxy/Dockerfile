# Multi-stage static Go binary build for eval proxy.
# CGO_ENABLED=0 ensures static binary (no glibc dependency on runtime).
# Non-root user for minimal permissions.

FROM golang:1.24-alpine AS builder

# Build args
ARG GOHASH

# Install git (needed for module downloads) and make
RUN apk add --no-cache git make

# Create app directory
WORKDIR /app

# Copy go mod and sum files
COPY go.mod go.sum ./

# Download dependencies (prefer go.sum hashes if provided)
RUN go mod download

# Copy source code
COPY internal/ ./internal/
COPY cmd/ ./cmd/
COPY configs/ ./configs/

# Build static binary
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -a -installsuffix c -o eval-proxy ./cmd/eval-proxy/

# Final stage: minimal runtime image
FROM alpine:3.20 AS runtime

# Create non-root user
RUN addgroup -S appgroup && adduser -S appuser -G appgroup

# Copy binary from builder
COPY --from=builder /app/eval-proxy /usr/local/bin/eval-proxy

# Set working directory
WORKDIR /workspace

# Create directories for runtime
RUN mkdir -p /workspace/results /workspace/ledger \
    && chown -R appuser:appgroup /workspace

# Switch to non-root user
USER appuser

# Expose the listen port
EXPOSE 8787

# Environment defaults (can be overridden at runtime)
ENV LISTEN_ADDR=127.0.0.1:8787 \
    UPSTREAM_URL= \
    MAX_BUDGET_USD=0

# Entry point
ENTRYPOINT ["/usr/local/bin/eval-proxy"]
