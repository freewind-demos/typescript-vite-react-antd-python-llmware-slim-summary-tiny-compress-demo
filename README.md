# TypeScript Vite React Antd Python LLMWare Slim Summary Tiny Compress Demo

## 简介

这个 Demo 演示如何把 `llmware/slim-summary-tiny` 做成一个本地网页压缩器。

它偏 `point list`，适合观察“把聊天压成要点清单”这一路线。

## 快速开始

### 环境要求

- Node.js 20+
- pnpm
- Python 3.10+

### 运行

```bash
cd /Users/peng.li/workspace/freewind-demos/typescript-vite-react-antd-python-llmware-slim-summary-tiny-compress-demo
pnpm run dev
```

默认地址：

- 前端：`http://127.0.0.1:46417`
- 后端：`http://127.0.0.1:39417`

## 注意事项

- 首次运行会下载较大的 causal 模型。
- 这条路线更像抽要点，不一定给连贯段落。

## 教程

1. 关键概念、背景

如果你的目标是把聊天历史压成可检索条目，这种 bullet list 风格值得试。

2. demo 原理

前端在 [src/App.tsx](/Users/peng.li/workspace/freewind-demos/typescript-vite-react-antd-python-llmware-slim-summary-tiny-compress-demo/src/App.tsx:1) 收集输入，后端在 [server/main.py](/Users/peng.li/workspace/freewind-demos/typescript-vite-react-antd-python-llmware-slim-summary-tiny-compress-demo/server/main.py:1) 依据 [demo.config.json](/Users/peng.li/workspace/freewind-demos/typescript-vite-react-antd-python-llmware-slim-summary-tiny-compress-demo/demo.config.json:1) 选择模型与 prompt。

3. 关键代码解读

这个 demo 会把 prompt 固定成 `Python list` 风格输出，再在后端做要点拆分。
