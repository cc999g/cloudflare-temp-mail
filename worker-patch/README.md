# temp-mail-api：TG 转发支持可点击链接

## 改了什么

把「邮件转发到 Telegram」的内容从纯文本改成 Telegram HTML，锚文本保留为可点击文字，裸网址自动变成链接。

1. 重写 `parseMail`：优先用邮件 HTML 正文转换，`<a href="URL">文字</a>` → `<a href="URL">文字</a>`（Telegram HTML），只放行 `http/https/mailto`；纯文本邮件走 URL 自动识别；图片锚点（跟踪像素）直接丢弃。
2. 所有正文做 HTML 转义（`& < > "`），避免 Telegram 400。
3. 截断按「可见字符」算，最多 1000 字，且不会截断在标签中间，未闭合的 `<a>` 会自动补齐。
4. 三处发送点加 `parse_mode:"HTML"`：全局推送、`/mails` 查看、翻页回调。
5. 全局推送失败时自动回退成纯文本重发，不会因为解析格式问题丢推送（对应 12-03 那次 webhook 500）。

## 部署记录

- Worker：`temp-mail-api`（`https://mail-api.yccm.de5.net`）
- 新版本：`d2d2bd8b-a0af-44dd-8676-f25c3cbcb445`（tag `tg-html-links`），已切 100% 流量
- 兼容性、D1、KV、全部环境变量、`TELEGRAM_BOT_TOKEN` secret 均沿用未动（部署用 `--keep-vars`，并核对过版本绑定清单）

回滚到改造前版本：

```bash
npx wrangler versions deploy 34799d43-cb49-4d2d-9ea7-810c96a20232@100% --yes
```

## 文件说明

| 文件 | 用途 |
|---|---|
| `worker.patched.js` | 改造后的 Worker 代码（当前线上版本） |
| — | 改造前产物建议本地留存，仓库不收录（含完整打包代码，体积大） |
| `patch_worker.py` | 打补丁脚本，对原始 worker.js 重新生成 patched 版本，可复现 |

## 重新部署

```bash
export CLOUDFLARE_API_TOKEN=<token>
export CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID>
npx wrangler versions upload --keep-vars --tag <tag> --message <msg>
npx wrangler versions deploy <version-id>@100% --yes
```

## 已验证 / 待验证

- 已通过：语法检查、`parseMail` 隔离单测（HTML 邮件、纯文本、危险协议、超长截断）、线上 `/open_api/settings` 200、`/admin/telegram/status` 能读到 webhook（说明 secret 未丢）。
- 待人工确认：Telegram 里实际显示效果（已发一条 `/mails` 测试消息到 7427984783 的会话）。

## 遗留

GitHub token 仍是失效状态，本次改动还没推回 `cc999g/cloudflare-temp-mail`；仓库里目前只有部署文档，没有源码，建议后续把 `worker.patched.js` 和 `patch_worker.py` 一并入库备份。
