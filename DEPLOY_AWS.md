# Deploying to AWS (EC2 + RDS + Docker)

Architecture: **GitHub -> EC2 (Docker: nginx + gunicorn/Django) -> RDS PostgreSQL**.
Region suggestion for India: `ap-south-1` (Mumbai). Do everything in one region.

> **Cost safety first.** New AWS accounts get a credit-based Free Plan (about $100 in credits, plus more for onboarding activities; the plan expires after about six months or when credits run out). Accounts that ever existed before do not get this. Check the Billing console for your own offer, set an **AWS Budget with an email alert** before creating anything, and follow the **Teardown** section when you finish.

## 0. Prerequisites

- AWS account with MFA on the root user, and a normal IAM user for daily use
- This project pushed to a GitHub repo (public is easiest; **never commit `.env`**)
- An SSH key pair created in the EC2 console (download the `.pem`)

## 1. Network and security groups

Use the default VPC. Create two security groups:

| Group | Inbound rules |
|---|---|
| `web-sg` (EC2) | TCP 22 from **My IP**; TCP 80 from anywhere (`0.0.0.0/0`) |
| `db-sg` (RDS) | TCP 5432 **from `web-sg` only** (select the security group as the source) |

## 2. Create the database (RDS)

Console -> RDS -> Create database:

- Engine: **PostgreSQL**, template **Free tier / Dev-Test**, smallest instance class (e.g. `db.t4g.micro`), storage 20 GB
- DB identifier `meetings-db`, master user `postgres`, set a strong password (save it)
- **Public access: No**, VPC security group: `db-sg`
- Initial database name: `meetings`
- Wait until status is *Available*, then copy the **endpoint** (looks like `meetings-db.xxxx.ap-south-1.rds.amazonaws.com`)

## 3. Launch the server (EC2)

Console -> EC2 -> Launch instance:

- Image: **Ubuntu Server 24.04 LTS**
- Type: the smallest your plan allows (e.g. `t3.micro`)
- Key pair: the one you created; security group: `web-sg`
- Storage: 8-15 GB

Connect and install Docker:

```bash
chmod 400 your-key.pem
ssh -i your-key.pem ubuntu@<EC2_PUBLIC_IP>

sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker ubuntu && exit        # log out and back in so the group applies
```

## 4. Deploy the app

```bash
ssh -i your-key.pem ubuntu@<EC2_PUBLIC_IP>
git clone https://github.com/<your-username>/meeting-notes-api.git
cd meeting-notes-api
cp .env.example .env
nano .env
```

Set these in `.env`:

```
DJANGO_SECRET_KEY=<generate: python3 -c "import secrets;print(secrets.token_urlsafe(50))">
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=<EC2_PUBLIC_IP>
POSTGRES_HOST=<your RDS endpoint>
POSTGRES_DB=meetings
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<your RDS password>
```

Start it:

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs -f web      # migrations run automatically on start
```

Check: `http://<EC2_PUBLIC_IP>/` shows the web app; `http://<EC2_PUBLIC_IP>/api/health/` returns `{"status": "ok"}` and `http://<EC2_PUBLIC_IP>/api/docs/` shows Swagger.

Create an admin user (optional): `docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser`

Notes:
- The EC2 public IP changes if you stop and start the instance. An Elastic IP keeps it fixed but is billed when not attached to a running instance.
- If the site returns `400 Bad Request`, the IP or domain is missing from `DJANGO_ALLOWED_HOSTS`.

## 5. Auto-deploy with GitHub Actions

In the GitHub repo -> Settings -> Secrets and variables -> Actions, add:

- `EC2_HOST`: the EC2 public IP
- `EC2_SSH_KEY`: the full contents of your `.pem` file

Now every push to `main` runs `ci.yml` (tests on PostgreSQL + docker build); when it passes, `deploy.yml` SSHes in, pulls, and restarts the containers.
If your EC2 IP changes, update `EC2_HOST`.

## 6. Optional: HTTPS

Point a domain (A record) at the instance, install Certbot on the host or put the app behind an Application Load Balancer with an ACM certificate. After HTTPS works, set `DJANGO_SECURE_COOKIES=True` and add your domain to `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.

## 7. Teardown (to stop all charges)

1. EC2 -> terminate the instance; release any Elastic IP
2. RDS -> delete the database (skip the final snapshot if you don't need it)
3. Delete unused EBS volumes/snapshots and the security groups
4. Check Billing -> Bills the next day to confirm nothing is still running

## Troubleshooting

| Symptom | Fix |
|---|---|
| `could not connect to server` | RDS security group must allow 5432 from `web-sg`; check `POSTGRES_HOST` |
| `DisallowedHost` / 400 | Add the IP/domain to `DJANGO_ALLOWED_HOSTS` |
| Can't SSH | Port 22 allowed from **your current IP** (it changes) and key file `chmod 400` |
| Actions deploy fails | Check `EC2_HOST`/`EC2_SSH_KEY` secrets; the user must be `ubuntu` |

## What to put on your resume (once it's live)

> **Meeting Notes API** | Django REST Framework, PostgreSQL, JWT, Docker, GitHub Actions, AWS (EC2 + RDS)
> - Built a REST API for meetings, transcripts and AI-generated summaries with JWT auth, owner-scoped data, filtering, search and pagination; 20 pytest tests
> - Containerized with Docker and nginx; CI on GitHub Actions with auto-deploy to AWS EC2 backed by RDS PostgreSQL

Only add the AWS wording after you have actually deployed it.
