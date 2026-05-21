module.exports = {
  apps: [
    {
      name: "sentinel",
      script: "python3",
      args: "-m sentinel.main run",
      cwd: __dirname,
      autorestart: true,
      watch: false,
      max_restarts: 20,
      restart_delay: 5000,
      env: {
        PYTHONUNBUFFERED: "1",
      },
    },
  ],
};
