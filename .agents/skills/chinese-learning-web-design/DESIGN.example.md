---
version: alpha
name: Chinese Learning Handout
description: A proposed design system for a Japanese-language Chinese course site.
colors:
  canvas: "#F8F6F1"
  paper: "#FFFFFF"
  ink: "#222428"
  muted: "#555E69"
  conversation: "#993D21"
  reading: "#343F83"
  focus: "#1457AD"
typography:
  body:
    fontFamily: "system-ui, sans-serif"
    fontSize: 16px
    lineHeight: 1.6
  heading:
    fontFamily: "system-ui, sans-serif"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 1.3
spacing:
  sm: 8px
  md: 16px
  lg: 24px
rounded:
  card: 12px
---

# 中文学习手册（示例，不是线上配色审计）

首页先露出「会話」「読解」；课内按「本文 → 単語 → 文法 → 宿題」组织。扭蛋是复习入口，不与首要课业按钮争注意力。课文区用纸白背景；会话与读解可用暖橙和靛蓝区别，但始终保留文字标签。

## 手机与反馈

- 375px 宽首屏能找到主学习操作；320px 检查无整页横向滚动，桌面避免过长行宽。
- 清楚标记加载、播放、暂停、等待学生回答和错误的状态；失败给重试，不仅靠颜色传达意思。
- 键盘焦点始终可见；视频有可见字幕或同页文本。页面主语言为日语，中文片段标明相应语言。
- 不自动播放音频；录音不是学生完成练习的条件。
- 玻璃效果最多用于非信息性装饰，并提供无透明、少动效的回退。
