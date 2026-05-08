# scrape 决策规则

## 默认停止条件

遇到以下情况，停止扩大采集并询问用户：

- 首页失败或连续超时。
- HTTP 403 / 404 / 429 / 5xx。
- 疑似验证码、Cloudflare、Access Denied。
- 疑似 JS 壳，静态抓不到正文。
- 文本过少，质量等级 C/D。
- 平均响应很慢或失败率过高。
- 超过默认预算：max-pages、total-timeout、max-failures。

## 升级浏览器渲染条件

只有同时满足以下条件才建议升级：

- 静态采集已落盘失败 meta。
- 页面内容对任务关键。
- 失败原因是 JS 壳或动态渲染。
- 用户明确允许继续。

以下情况不自动升级：

- 验证码。
- 登录墙。
- 付费墙。
- 明显反爬。
- 目标价值不明确。

## 需要确认的重操作

执行以下行为前需询问用户：

- max-pages > 10。
- 单个栏目/列表页采集超过 20 条。
- 用户要求全量采集某个栏目、新闻列表、产品列表或分页列表。
- workers > 4。
- total-timeout > 300 秒。
- 跨域采集。
- 下载附件或大文件。
- 浏览器渲染。
- 代理或外部采集服务。
- 登录态采集。

## 采集结果等级

- A：入口页成功，高质量页面 >= 2，无 block，推荐进入整理。
- B：入口页成功，有可用内容，但部分页面失败，可进入整理但需注意缺页。
- C：内容偏少或结构不完整，只适合参考。
- D：入口失败、验证码、JS 壳、403、超时，不建议整理。

## 失败建议

- timeout -> ask_user 或 increase_timeout。
- js_shell -> ask_user_then_browser_render。
- block_page/captcha -> stop。
- http_404 -> check_url。
- http_403/http_429 -> stop_or_later。
- low_text -> ask_user_or_seed_url。
