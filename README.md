<h1 align="center"><img src="frontend/public/favicon.svg" width="32" alt=""> AlgoCheck</h1>

AlgoCheck 是一个在本地运行的**多智能体算法出题与验题工具**。输入知识点，就能生成一道带样例和解法的算法题。手头已有题目时，也可以直接提交题面和 Python 代码，检查解法有没有遗漏边界情况。

AlgoCheck 会独立生成一份参考解，和待检程序一起运行。两份答案不一致时，工作台会列出触发分歧的输入、双方的输出和可能的原因。开启自动修复后，还可以直接对照修改前后的代码和测试结果。

## 主要功能

| 模块 | 功能 |
| --- | --- |
| **自动出题** | 按知识点、难度和数据规模生成题面、输入输出要求与样例。可以先修改题面，确认后再生成解法和测试用例。 |
| **题目诊断** | 从已有题面提取数据范围和约束，检查提交的 Python 程序。只提供题面时，系统会自动编写待检程序。 |
| **测试与修复** | 用边界、随机和定向用例检查程序。发现分歧时，可以逐步简化反例，定位错误并自动修复，最多修复两轮。 |
| **实验中心** | 在同一组程序上比较样例测试、双解对拍和变形测试的检出率与误报率，也可以并排对照多次运行的结果。 |
| **运行记录** | 回放智能体的协作过程，查看每轮测试的输入输出和代码改动，或将题面、程序与测试数据打包导出。 |

## Demo

[![工作台演示如何发现反例、修复代码并进行独立复检](docs/media/repair.gif)](docs/AlgoCheck-demo.mp4)

<p align="center">
  <a href="docs/AlgoCheck-demo.mp4"><strong>▶ 完整演示 · 自动出题与代码修复</strong></a>
  &nbsp; · &nbsp; 06:05 &nbsp; · &nbsp;
  <a href="https://github.com/CGCG-1/AlgoCheck/raw/refs/heads/main/docs/AlgoCheck-demo.mp4">下载 MP4</a>
</p>

<details>
<summary>查看工作台与诊断结果截图</summary>

![自动出题与智能体协作图](docs/media/workbench.png)

![反例、诊断结果与修复前后的测试结果](docs/media/repair.png)

</details>

## 智能体如何协作

**Author** 负责出题或解析题面。题面确认后，**Solver** 编写解法或沿用提交的代码，**Reference** 只根据题面独立编写参考解。**Tester** 针对容易遗漏的边界条件设计测试用例。

工作台在 Docker 中运行两份程序，逐一比较它们对同一批输入给出的答案，这就是**双解对拍**。如果两份解法恰好犯了同一个错，对拍就可能漏检。对于支持**变形测试**的题目，系统还会按规则改变输入，检查答案是否随之发生了预期的变化。

发现异常后，**Critic** 结合题面、代码和运行结果，判断问题出在待检程序、参考解还是题面本身。确认是代码问题后，对应的智能体负责修复。系统先重跑原有用例，再用未参与修复的新输入独立复检。

![AlgoCheck 系统架构图，展示 Vue 工作台、FastAPI 调度、五个智能体与 Docker 测试环境](docs/media/architecture.png)

## 在本地运行 AlgoCheck

### 启动工作台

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

打开 [本地工作台](http://127.0.0.1:8000)，点击「运行示例」。内置演示会实际运行 Python 程序，诊断和修复使用预置版本，无需 API 密钥或 Docker。

「运行记录」里可以回看[演示视频](docs/AlgoCheck-demo.mp4)中的两次任务，包括[自动出题](http://127.0.0.1:8000/?job=5c8eb03d67174bf3ae47feca3d77a683)和[代码诊断](http://127.0.0.1:8000/?job=f1e45f287d594e51ad23273fda9aece9)。

### 接入模型

自定义出题和检查自己的代码需要模型接口和 Docker。启动 Docker 的 Linux 容器引擎，准备运行镜像。

```sh
docker pull python:3.13-slim
```

按使用的模型选择一份配置，在项目根目录创建本地文件。

| 接口 | 配置 |
| --- | --- |
| Qwen / DeepSeek | 将 [`.envqwds.example`](.envqwds.example) 复制为 `.envqwds`，只填写要使用的模型密钥。混合分工需要两个密钥。 |
| 默认接口 | 将 [`.env.example`](.env.example) 复制为 `.env`，填写 `LLM_BASE_URL`、`LLM_API_KEY` 和 `LLM_MODEL_ID`。 |

重启后端，在「运行方式」中选择「学校模型」，打开「更多设置」里的「模型分工」选择已配置的模型。使用在线模型时，题面和代码会发送给所选服务，执行待检程序的 Docker 容器禁用网络。密钥只保存在本机。

待检程序使用 Python 标准库，从标准输入读取整数数组、带整数参数 K 的数组或字符串，向标准输出打印一个整数。双解对拍主要使用小规模输入，开启「规模测试」可以另测待检程序在较大输入上的耗时与内存。

### 开发和测试

修改前端时，使用 Node.js 22.12 或更高版本。在 `frontend` 目录执行 `npm ci` 和 `npm run dev`，打开 [Vite 开发页面](http://127.0.0.1:5173)。开发服务器将 API 请求转发到本地后端。执行 `npm run build` 更新 `frontend/dist`。

激活虚拟环境后，在项目根目录运行离线测试和命令行示例。

```sh
python -m pytest backend/tests -q
python scripts/demo_run.py --preset pairs
```
