# CylinderTracker 部署说明（GitHub + 公司自托管 Runner）

## 1. 代码已包含的部署能力
- GitHub 工作流：`.github/workflows/deploy-self-hosted.yml`
- GitHub 远程 SSH 工作流：`.github/workflows/deploy-ssh-linux.yml`
- Windows 部署脚本：`scripts/deploy.ps1`
- Linux 部署脚本：`scripts/deploy.sh`
- 环境变量模板：`.env.example`
- 生产入口：`wsgi.py`

## 2. 两种部署方式（任选其一）
1. 自托管 Runner 部署（推荐公司内网）
   - 代码 push 到 main 自动部署。
   - 服务器上运行 GitHub Runner，工作流在服务器本机执行。
2. SSH 远程部署（手动触发）
   - 在 GitHub Actions 中手动运行 `Deploy Linux Over SSH`。
   - GitHub Actions 打包代码，通过 SSH 传到目标 Linux 服务器并执行部署脚本。

## 3. 第一次上线前准备
1. 在 GitHub 仓库开启 Actions。
2. 如使用自托管方式：在公司服务器安装并注册 self-hosted runner 到当前仓库。
3. 如使用 SSH 方式：确保目标服务器可 SSH 登录，且有 python3、tar、bash。
3. 在服务器部署目录准备 `.env`（可先从 `.env.example` 复制）。
4. 确认服务器可用 Python（Windows: `python`，Linux: `python3`）。
5. 放行应用端口（默认 5001）并配置内网反向代理（推荐 Nginx/IIS）。

## 4. GitHub 仓库变量（Settings -> Secrets and variables -> Actions -> Variables）
- `APP_PORT`：应用端口，默认 `5001`
- `DEPLOY_ROOT_WINDOWS`：Windows 服务器部署目录（如 `C:\apps\CylinderTracker`）
- `DEPLOY_ROOT_LINUX`：Linux 服务器部署目录（如 `/opt/CylinderTracker`）

## 5. GitHub 仓库 Secrets（仅 SSH 方式需要）
- `DEPLOY_SSH_HOST`：目标服务器地址
- `DEPLOY_SSH_USER`：SSH 用户名
- `DEPLOY_SSH_KEY`：私钥内容（PEM）
- `DEPLOY_SSH_PORT`：SSH 端口（可选，默认 22）

## 6. 部署触发方式
- 推送到 `main` 分支自动触发。
- 自托管：`Deploy Self Hosted`
- 远程 SSH：`Deploy Linux Over SSH`（手动触发）

## 7. 发布行为说明
1. 拉取最新代码。
2. 同步到部署目录（保留 `instance/`、`static/uploads/tasks/`、`.env`）。
3. 创建/复用虚拟环境并安装依赖。
4. 用 waitress 启动服务（模块：`wsgi:app`）。
5. 自动请求 `/healthz`，返回 200 才算发布成功。

## 8. 上线后检查
1. 打开 `http://服务器IP:5001/login`。
2. 登录后检查台账、任务、邮件规则页面是否正常。
3. 检查附件上传目录是否保留历史文件。
4. 检查部署日志：
   - Windows：Actions job log
   - Linux：`${DEPLOY_ROOT}/logs/app.log`

## 9. 生产配置建议
- `APP_DEBUG=False`
- 多实例部署时，仅保留一个实例设置 `RUN_SCHEDULER=True`，其余实例设为 `False`，避免重复发邮件和重复定时任务。
- `SCHEDULER_CRON_MINUTE=*` 表示每分钟检查一次，可按需调整。

## 10. 注意事项
- `app.py` 内置了 APScheduler 定时任务，建议同一环境仅保留一个应用实例，避免重复触发。
- 当前默认数据库是 SQLite，生产请务必做好 `instance/` 目录与数据库文件备份。
- 首次部署若提示 `.env` 缺失，脚本会自动生成模板并中止，填写后重跑即可。
