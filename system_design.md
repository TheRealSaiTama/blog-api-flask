# Blog API System Design - Scale to 1M DAU

## Executive Summary
This document outlines the system architecture and scaling strategy for the Blog API to handle 1 million daily active users (DAU) while maintaining 99.9% uptime. The design focuses on horizontal scaling, stateless architecture, and robust failure recovery mechanisms.

## 1. Goals & Objectives

### Primary Goals
- **Scale Target**: Support 1M daily active users
- **Performance**: 99.9% uptime (less than 8.76 hours of downtime per year)
- **Response Times**: Sub-200ms P95 for API endpoints
- **Throughput**: Handle 10,000+ concurrent requests

### Success Metrics
- API response time < 200ms for 95th percentile
- System availability > 99.9%
- Zero data loss during failures
- Successful deployment rate > 99%

## 2. Architecture Overview

### High-Level Architecture
```
┌─────────────────────────────────────────────────────────────────────────┐
│                            External Traffic                             │
├─────────────────────────────────────────────────────────────────────────┤
│  Cloudflare CDN (Global Edge)                                           │
├─────────────────────────────────────────────────────────────────────────┤
│  AWS Route53 (DNS) + AWS Certificate Manager                           │
├─────────────────────────────────────────────────────────────────────────┤
│  AWS Application Load Balancer (ALB) - Layer 7                          │
├─────────────────────────────────────────────────────────────────────────┤
│  Auto Scaling Group: Flask Containers (Docker)                          │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │  Flask App Instance 1    │  Flask App Instance 2    │  Instance N  │ │
│  │  ┌─────────────────────┐  │  ┌─────────────────────┐  │  ┌─────────┐ │ │
│  │  │   Application       │  │  │   Application       │  │  │   App   │ │ │
│  │  │   Logic             │  │  │   Logic             │  │  │  Logic  │ │ │
│  │  └─────────────────────┘  │  └─────────────────────┘  │  └─────────┘ │ │
│  │  ┌─────────────────────┐  │  ┌─────────────────────┐  │  ┌─────────┐ │ │
│  │  │   Redis Client      │  │  │   Redis Client      │  │  │  Redis  │ │ │
│  │  │   (Cache/Session)   │  │  │   (Cache/Session)   │  │  │ Client  │ │ │
│  │  └─────────────────────┘  │  └─────────────────────┘  │  └─────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────────────────────┤
│  Redis Cluster (ElastiCache) - Multi-AZ, Read Replicas                 │
├─────────────────────────────────────────────────────────────────────────┤
│  Amazon Aurora PostgreSQL - Multi-AZ, Read Replicas                    │
├─────────────────────────────────────────────────────────────────────────┤
│  AWS S3 - Static Assets (Images, Files)                                │
├─────────────────────────────────────────────────────────────────────────┤
│  AWS CloudWatch - Monitoring & Alerting                                │
├─────────────────────────────────────────────────────────────────────────┤
│  AWS CloudTrail - Audit Logging                                        │
└─────────────────────────────────────────────────────────────────────────┘
```

### Architecture Components

#### 1. **Load Balancing Layer**
- **AWS Application Load Balancer (ALB)**: Layer 7 load balancer with advanced routing
- **Health Checks**: Custom health check endpoints for application instances
- **SSL Termination**: Handles HTTPS certificates and encryption
- **Path-based Routing**: Routes different API endpoints to appropriate services

#### 2. **Application Layer**
- **Flask Containers**: Dockerized Flask applications in auto-scaling groups
- **Stateless Design**: No server-side sessions, JWT-based authentication
- **Horizontal Scaling**: Auto-scaling based on CPU/memory utilization
- **Health Endpoints**: `/health` for load balancer health checks

#### 3. **Caching Layer**
- **Redis Cluster**: Multi-AZ Redis cluster for session storage and caching
- **Cache Strategies**:
  - User sessions: 24-hour TTL
  - Popular posts: 1-hour TTL
  - User feeds: 5-minute TTL
  - Search results: 30-minute TTL

#### 4. **Data Layer**
- **Amazon Aurora PostgreSQL**: Primary database with read replicas
- **Connection Pooling**: PgBouncer for database connection management
- **Read/Write Splitting**: Writes to master, reads from replicas

#### 5. **Storage Layer**
- **AWS S3**: Static file storage (images, uploads)
- **CloudFront CDN**: Global content delivery for static assets

## 3. Traffic Flow

### Request Flow Architecture
```
Client Request → Cloudflare → Route53 → ALB → Flask Container → Redis/Business Logic
     ↓              ↓          ↓        ↓        ↓              ↓
   Global        DNS      SSL       Load      App         Cache/DB
   CDN         Resolution  Term     Balance   Logic       Query
```

### Detailed Request Lifecycle

1. **Client Request Initiation**
   - User initiates request from mobile app/web browser
   - Request hits Cloudflare's global edge network

2. **DNS Resolution**
   - Cloudflare resolves domain via AWS Route53
   - Returns optimal AWS region endpoint

3. **SSL/TLS Termination**
   - ALB terminates SSL connection
   - Validates certificate and forwards to target group

4. **Load Balancing**
   - ALB performs health checks on target instances
   - Routes traffic to healthy Flask containers
   - Implements sticky sessions for stateful operations (if needed)

5. **Application Processing**
   - Flask container receives request
   - Validates JWT token (stateless authentication)
   - Checks Redis cache for frequently accessed data
   - Executes business logic if cache miss

6. **Data Operations**
   - **Read Operations**: Query read replicas via PgBouncer
   - **Write Operations**: Route to Aurora master instance
   - **Cache Updates**: Invalidate/update Redis cache as needed

7. **Response Generation**
   - Flask serializes response data
   - Sets appropriate HTTP headers (caching, CORS)
   - Returns response through the same path

### Traffic Patterns & Scaling

#### Expected Traffic
- **Peak Hours**: 8 AM - 10 PM (user activity spikes)
- **Request Distribution**:
  - 70% Read operations (feed, post views, search)
  - 25% Write operations (posts, comments, likes)
  - 5% Authentication/authorization

#### Auto-Scaling Triggers
- **CPU Utilization**: Scale out when > 70% for 5 minutes
- **Memory Usage**: Scale out when > 80% for 3 minutes
- **Request Queue**: Scale out when ALB queue > 100 requests
- **Custom Metrics**: Scale based on cache hit ratio, DB connection pool

## 4. Caching Strategy

### Multi-Layer Caching Architecture

#### 1. **Application-Level Caching (Redis)**
```python
# Configuration
REDIS_CONFIG = {
    'host': 'prod-redis-cluster.xxxxx.clustercfg.use1.cache.amazonaws.com',
    'port': 6379,
    'password': os.getenv('REDIS_PASSWORD'),
    'ssl': True,
    'decode_responses': True
}

# Cache Keys Strategy
def get_cache_key(pattern, *args):
    return f"blog_api:{pattern}:{':'.join(map(str, args))}"

# Popular Posts Cache (1 hour TTL)
POPULAR_POSTS_KEY = get_cache_key('popular_posts', limit=10)

# User Feed Cache (5 minutes TTL)
USER_FEED_KEY = get_cache_key('user_feed', user_id, page, limit)

# Search Results Cache (30 minutes TTL)
SEARCH_KEY = get_cache_key('search', query, page, limit)
```

#### 2. **Cache Invalidation Strategy**
- **Write Operations**: Invalidate related cache keys
- **Time-based Expiration**: Automatic cleanup via TTL
- **LRU Eviction**: Redis handles memory pressure automatically

#### 3. **Cache Hit Ratios Target**
- **User Feeds**: > 85% hit ratio
- **Popular Posts**: > 90% hit ratio
- **Search Results**: > 70% hit ratio
- **User Sessions**: > 95% hit ratio

### Redis Cluster Configuration

#### Production Redis Setup
```bash
# Redis Cluster Configuration
redis-cli --cluster create \
  prod-redis-001.xxxxx.0001.use1.cache.amazonaws.com:6379 \
  prod-redis-002.xxxxx.0001.use1.cache.amazonaws.com:6379 \
  prod-redis-003.xxxxx.0001.use1.cache.amazonaws.com:6379 \
  --cluster-replicas 1
```

#### Cluster Specifications
- **Node Types**: cache.t4g.medium (2 vCPU, 3.09 GB RAM)
- **Shard Count**: 3 shards with 1 replica each
- **Multi-AZ**: Enabled for high availability
- **Backup**: Daily snapshots with 7-day retention

## 5. Database Scaling Strategy

### Database Architecture Evolution

#### Current State (SQLite)
- Single file database
- No replication or backup strategy
- Limited concurrent connections

#### Target State (Amazon Aurora PostgreSQL)

```
┌─────────────────────────────────────────────────────────────┐
│                Amazon Aurora PostgreSQL                     │
├─────────────────────────────────────────────────────────────┤
│  Writer Instance (db.r6g.xlarge)                           │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Primary Database                                   │   │
│  │  • All write operations                             │   │
│  │  • Connection pooling via PgBouncer                 │   │
│  │  • Automated backups (daily)                        │   │
│  └─────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────┤
│  Reader Instances (2x db.r6g.large)                        │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Read Replica 1    │  Read Replica 2                 │   │
│  │  • Read queries    │  • Read queries                 │   │
│  │  • Reporting       │  • Analytics                    │   │
│  └─────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────┤
│  Connection Pooling Layer (PgBouncer)                     │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Pool Manager      │  Load Balancer                  │   │
│  │  • 100 connections │  • Route reads to replicas      │   │
│  │  • Queue management│  • Route writes to master        │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### Database Migration Strategy

#### Phase 1: Foundation (Current)
- Migrate from SQLite to PostgreSQL
- Implement basic read/write separation
- Add connection pooling

#### Phase 2: High Availability (Month 3)
- Implement Aurora read replicas
- Add automated failover
- Implement cross-region replication

#### Phase 3: Advanced Scaling (Month 6)
- Database sharding by user_id
- Implement database proxies
- Add advanced caching layers

### Connection Management

#### PgBouncer Configuration
```ini
# /etc/pgbouncer/pgbouncer.ini
[databases]
blog_production = host=aurora-cluster.cluster-xxxxx.us-east-1.rds.amazonaws.com port=5432

[pgbouncer]
pool_mode = transaction
listen_port = 6432
listen_addr = *
auth_type = md5
auth_file = /etc/pgbouncer/userlist.txt

# Pool settings
max_client_conn = 1000
default_pool_size = 25
min_pool_size = 5
reserve_pool_size = 5
```

### Query Optimization Strategy

#### Read Query Optimization
```sql
-- Optimized popular posts query with indexes
CREATE INDEX CONCURRENTLY idx_posts_likes_created ON posts(like_count DESC, created_at DESC);

-- Optimized user feed query
CREATE INDEX CONCURRENTLY idx_posts_user_created ON posts(user_id, created_at DESC);

-- Search optimization
CREATE INDEX CONCURRENTLY idx_posts_search ON posts USING gin(to_tsvector('english', title || ' ' || content));
```

#### Write Operation Batching
- Batch multiple likes into single transaction
- Implement queue-based comment processing
- Use deferred constraints for bulk operations

## 6. Load Balancer Technology Choice

### AWS Application Load Balancer (ALB) - Recommended

#### Why ALB?
1. **Layer 7 Intelligence**: Content-based routing, path-based routing
2. **AWS Integration**: Native integration with AWS ecosystem
3. **Auto Scaling**: Built-in integration with Auto Scaling Groups
4. **Security**: AWS WAF integration, SSL/TLS termination
5. **Health Checks**: Advanced health check capabilities
6. **Cost Effective**: Pay-per-use pricing model

#### ALB Configuration Strategy

```yaml
# Target Group Configuration
TargetGroup:
  Name: blog-api-targets
  Protocol: HTTP
  Port: 5000
  TargetType: ip
  HealthCheck:
    Path: /health
    IntervalSeconds: 30
    TimeoutSeconds: 5
    HealthyThresholdCount: 2
    UnhealthyThresholdCount: 2
    Matcher:
      HttpCode: "200"

# Load Balancer Configuration
LoadBalancer:
  Name: blog-production-alb
  Type: application
  Scheme: internet-facing
  SecurityGroups:
    - blog-alb-sg
  Subnets:
    - subnet-public-1
    - subnet-public-2
```

#### Alternative Considerations

**Nginx**: Considered but rejected due to:
- Manual scaling complexity
- No native AWS integration
- Additional operational overhead

**HAProxy**: Considered but rejected due to:
- No managed service offering
- Complex configuration management
- Limited AWS ecosystem integration

## 7. Deployment Strategy

### Docker Container Strategy

#### Multi-Stage Dockerfile
```dockerfile
# Stage 1: Builder
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Production
FROM python:3.11-slim as production
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY . .
RUN useradd --create-home --shell /bin/bash app
USER app
EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "app:app"]
```

#### Production Container Specifications
- **Base Image**: python:3.11-slim (security, minimal size)
- **Worker Processes**: 4 workers per container (CPU core matching)
- **Memory Limit**: 1GB per container
- **Health Check**: Custom health endpoint

### Deployment Pipeline

#### Infrastructure as Code (Terraform)
```hcl
# Auto Scaling Group Configuration
resource "aws_launch_template" "blog_api" {
  name_prefix   = "blog-api-"
  image_id      = data.aws_ami.amazon_linux_2.id
  instance_type = "t3.medium"

  user_data = base64encode(templatefile("user_data.sh", {
    docker_compose = file("docker-compose.yml")
  }))
}

resource "aws_autoscaling_group" "blog_api" {
  desired_capacity     = 3
  max_size            = 10
  min_size            = 2
  vpc_zone_identifier = data.aws_subnets.public.ids

  launch_template {
    id      = aws_launch_template.blog_api.id
    version = "$Latest"
  }

  tag {
    key                 = "Environment"
    value               = "production"
    propagate_at_launch = true
  }
}
```

#### Deployment Process

1. **Code Commit**: Developer pushes to main branch
2. **CI/CD Pipeline**:
   - Run tests (unit, integration)
   - Build Docker image
   - Push to Amazon ECR
   - Update ECS service

3. **Blue-Green Deployment**:
   - Deploy to staging environment
   - Run integration tests
   - Gradually shift traffic (10% → 50% → 100%)
   - Monitor error rates and performance

4. **Rollback Strategy**:
   - Automated rollback on error rate > 1%
   - Manual rollback capability within 30 minutes

### Environment Strategy

#### Multi-Environment Architecture
```
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ Development │  │   Staging   │  │ Production  │
├─────────────┤  ├─────────────┤  ├─────────────┤
│ 1 instance  │  │ 2 instances │  │ 3+ instances│
│ No ALB      │  │ ALB + ASG   │  │ ALB + ASG   │
│ SQLite      │  │ Aurora Dev  │  │ Aurora Prod │
│ Local Redis │  │ Redis Dev   │  │ Redis Prod  │
└─────────────┘  └─────────────┘  └─────────────┘
        │           │                    │
        └───────────┼────────────────────┘
                    │
            Production Traffic
```

## 8. Failure Recovery Strategy

### High Availability Architecture

#### Multi-AZ Deployment
```
┌─────────────────────────────────────────────────────────────────┐
│                    AWS Region: us-east-1                        │
├─────────────────────────────────────────────────────────────────┤
│  Availability Zone A          │  Availability Zone B           │
├────────────────────────────────┼────────────────────────────────┤
│  Flask Container 1            │  Flask Container 3             │
│  Flask Container 2            │  Flask Container 4             │
│  Redis Replica 1              │  Redis Replica 2               │
│  Aurora Reader 1              │  Aurora Reader 2               │
└────────────────────────────────┴────────────────────────────────┘
│                    Aurora Writer (Multi-AZ)                     │
└─────────────────────────────────────────────────────────────────┘
```

### Failure Scenarios & Recovery

#### 1. **Single Container Failure**
- **Detection**: ALB health check fails
- **Recovery**: ALB removes unhealthy target
- **Auto-scaling**: Launches replacement instance
- **Time to Recovery**: < 2 minutes

#### 2. **Database Failure**
- **Detection**: Connection pool timeout
- **Recovery**: Automatic failover to read replica
- **Data Consistency**: Synchronous replication ensures zero data loss
- **Time to Recovery**: < 30 seconds

#### 3. **Redis Cluster Failure**
- **Detection**: Cache miss rate increases
- **Recovery**: Application degrades gracefully (cache-aside pattern)
- **Fallback**: Direct database queries until cache recovery
- **Time to Recovery**: < 5 minutes

#### 4. **Availability Zone Failure**
- **Detection**: Multiple instance failures in same AZ
- **Recovery**: ALB routes traffic to healthy AZ
- **Capacity**: Auto-scaling ensures sufficient capacity in remaining AZ
- **Time to Recovery**: < 5 minutes

### Monitoring & Alerting Strategy

#### Key Metrics to Monitor

##### Application Metrics
- Response time (P50, P95, P99)
- Error rate by endpoint
- Request throughput
- Cache hit ratio

##### Infrastructure Metrics
- CPU utilization across instances
- Memory usage patterns
- Disk I/O and network I/O
- Database connection pool usage

##### Business Metrics
- Daily active users
- Posts created per hour
- Average session duration
- User engagement rates

#### Alerting Rules

```yaml
# Critical Alerts (Immediate Response Required)
- Response Time P95 > 500ms for 5 minutes
- Error Rate > 1% for 3 minutes
- Database Connection Pool > 90% utilization
- Cache Hit Ratio < 70% for 10 minutes

# Warning Alerts (Investigation Required)
- CPU Utilization > 80% for 15 minutes
- Memory Usage > 85% for 10 minutes
- Failed Health Checks > 2 in 5 minutes

# Info Alerts (Monitoring)
- Deployment Started
- Auto-scaling Triggered
- Database Failover Occurred
```

### Disaster Recovery Plan

#### Recovery Time Objectives (RTO)
- **Critical Functions**: < 4 hours
- **Important Functions**: < 24 hours
- **Standard Functions**: < 72 hours

#### Recovery Point Objectives (RPO)
- **User Data**: Zero data loss (synchronous replication)
- **Application Logs**: < 5 minutes loss acceptable
- **Analytics Data**: < 1 hour loss acceptable

#### Backup Strategy
- **Database**: Automated daily snapshots, point-in-time recovery
- **Application**: Git-based version control with immutable deployments
- **Configuration**: Infrastructure as code with state management

## 9. Security Considerations

### Production Security Measures

#### Network Security
- **VPC Isolation**: Private subnets for application and database
- **Security Groups**: Least privilege access between components
- **WAF Integration**: AWS WAF for application-level protection

#### Data Protection
- **Encryption at Rest**: AES-256 encryption for all data
- **Encryption in Transit**: TLS 1.3 for all communications
- **Key Management**: AWS KMS for encryption key management

#### Access Control
- **IAM Roles**: Principle of least privilege for all services
- **JWT Security**: Short-lived tokens with rotation strategy
- **API Rate Limiting**: Prevent abuse and DoS attacks

## 10. Cost Optimization Strategy

### Infrastructure Cost Management

#### Right-Sizing Strategy
- **Development**: t3.micro instances
- **Staging**: t3.small instances
- **Production**: t3.medium baseline, auto-scale to t3.large

#### Cost Monitoring
- **Budget Alerts**: 80% of monthly budget
- **Unused Resource Cleanup**: Automated identification and termination
- **Reserved Instances**: 1-3 year commitments for predictable workloads

### Estimated Monthly Costs (1M DAU)

| Component | Cost/Month | Notes |
|-----------|------------|-------|
| ALB | $20 | 100GB data processed |
| Flask Instances | $150 | 3-5 t3.medium instances |
| Aurora PostgreSQL | $300 | Writer + 2 readers |
| Redis Cluster | $100 | 3 shards, 1 replica each |
| S3 + CloudFront | $50 | Static assets |
| Monitoring | $30 | CloudWatch metrics |
| **Total** | **$650** | Baseline production costs |

## 11. Implementation Roadmap

### Phase 1: Foundation (Month 1-2)
- [ ] Migrate to PostgreSQL with basic replication
- [ ] Implement Redis caching layer
- [ ] Deploy to AWS with basic ALB setup
- [ ] Implement monitoring and alerting

### Phase 2: Scale Preparation (Month 3-4)
- [ ] Implement auto-scaling groups
- [ ] Add read replicas for database
- [ ] Optimize application performance
- [ ] Load testing and capacity planning

### Phase 3: Advanced Scaling (Month 5-6)
- [ ] Multi-AZ deployment
- [ ] Advanced caching strategies
- [ ] Database sharding implementation
- [ ] Global CDN setup

### Phase 4: Optimization (Month 7-8)
- [ ] Performance tuning and optimization
- [ ] Cost optimization implementation
- [ ] Advanced monitoring setup
- [ ] Disaster recovery testing

## Conclusion

This system design provides a scalable, reliable, and cost-effective architecture for handling 1M daily active users. The design emphasizes horizontal scaling, stateless application design, and robust failure recovery mechanisms. By implementing this architecture with proper monitoring and automation, we can achieve the target of 99.9% uptime while maintaining excellent user experience.

The modular design allows for incremental scaling and optimization, ensuring that we can grow the system efficiently as user base expands while maintaining operational excellence.
