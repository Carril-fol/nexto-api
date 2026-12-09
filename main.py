import uvicorn

if __name__ == "__main__":
    # Trust X-Forwarded-For from any peer: Render's proxy is always in front and its IP isn't fixed.
    # Without it request.client is the proxy, and every user shares one rate-limit bucket.
    uvicorn.run("app.app:app", host="0.0.0.0", log_level="info", forwarded_allow_ips="*")
