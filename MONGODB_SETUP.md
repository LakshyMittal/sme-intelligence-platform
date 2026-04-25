# MongoDB Atlas Setup Guide

## Step 1 — Create a free cluster
1. Go to https://cloud.mongodb.com
2. Sign up / Log in
3. Click "Create" → Choose **M0 Free** tier
4. Region: **Mumbai (ap-south-1)** — closest to India
5. Cluster name: `sme-platform`
6. Click "Create Deployment"

## Step 2 — Create a database user
1. Go to **Database Access** (left sidebar)
2. Click **Add New Database User**
3. Username: `sme_admin`
4. Password: Generate a secure password (save it!)
5. Role: **Atlas Admin**
6. Click **Add User**

## Step 3 — Allow your IP
1. Go to **Network Access** (left sidebar)
2. Click **Add IP Address**
3. For development: Click **Allow Access from Anywhere** (0.0.0.0/0)
4. (For production, add only your Render server IP)

## Step 4 — Get your connection string
1. Go to **Database** (left sidebar)
2. Click **Connect** on your cluster
3. Choose **Drivers**
4. Select **Python** → **4.x or later**
5. Copy the connection string — looks like:
   ```
   mongodb+srv://sme_admin:<password>@sme-platform.xxxxx.mongodb.net/
   ```
6. Replace `<password>` with your actual password
7. Add database name at end:
   ```
   mongodb+srv://sme_admin:YOUR_PASS@sme-platform.xxxxx.mongodb.net/sme_platform?retryWrites=true&w=majority
   ```

## Step 5 — Add to .env
```
MONGODB_URI=mongodb+srv://sme_admin:YOUR_PASS@sme-platform.xxxxx.mongodb.net/sme_platform?retryWrites=true&w=majority
MONGODB_DB_NAME=sme_platform
```

## Verify connection
Run the backend and you should see:
```
✅ MongoDB connected: sme_platform
✅ MongoDB indexes created
```
