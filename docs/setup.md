# 在本地运行 AlgoCheck

## 启动工作台

推荐使用 Python 3.13。在项目根目录执行下面的命令。仓库已包含构建好的前端，首次体验无需安装 Node.js。

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock.txt
.venv/bin/python -m uvicorn algocheck.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

打开 [本地工作台](http://127.0.0.1:8000)，点击「运行示例」。内置演示会执行预置的 Python 程序，展示两份解法同时忽略负号时，变形测试怎样发现错误。诊断和修复使用预置版本，无需密钥或 Docker。

「运行记录」里可以回看[演示视频](AlgoCheck-demo.mp4)中的两次任务，包括[动态规划出题](http://127.0.0.1:8000/?job=5c8eb03d67174bf3ae47feca3d77a683)和[双段限长诊断](http://127.0.0.1:8000/?job=f1e45f287d594e51ad23273fda9aece9)。

## 接入模型

自定义出题和检查自己的代码需要模型接口和 Docker。启动 Docker 的 Linux 容器引擎，准备运行镜像。

```sh
docker pull python:3.13-slim
```

按使用的模型选择一份配置，在项目根目录创建本地文件。

| 接口 | 配置 |
| --- | --- |
| Qwen / DeepSeek | 将 [`.envqwds.example`](../.envqwds.example) 复制为 `.envqwds`，只填写要使用的模型密钥。混合分工需要两个密钥。 |
| 默认接口 | 将 [`.env.example`](../.env.example) 复制为 `.env`，填写 `LLM_BASE_URL`、`LLM_API_KEY` 和 `LLM_MODEL_ID`。 |

重启后端，在「运行方式」中选择「学校模型」，打开「更多设置」里的「模型分工」选择已配置的模型。使用在线模型时，题面和代码会发送给所选服务，执行待检程序的 Docker 容器禁用网络。密钥只保存在本机。

待检程序使用 Python 标准库，从标准输入读取整数数组、带整数参数 K 的数组或字符串，向标准输出打印一个整数。双解对拍主要使用小规模输入，开启「规模测试」可以另测待检程序在较大输入上的耗时与内存。

## 开发和测试

修改前端时，使用 Node.js 22.12 或更高版本。在 `frontend` 目录执行 `npm ci` 和 `npm run dev`，打开 [Vite 开发页面](http://127.0.0.1:5173)。开发服务器将 API 请求转发到本地后端。执行 `npm run build` 更新 `frontend/dist`。

激活虚拟环境后，在项目根目录运行离线测试和命令行示例。

```sh
python -m pytest backend/tests -q
python scripts/demo_run.py --preset pairs
```
