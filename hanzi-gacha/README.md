# 🎰 汉字扭蛋机 · Hanzi Gacha

一个用扭蛋机玩法学习汉语单词的网页小游戏。A gacha-machine game for learning Chinese words.

## 玩法 How to play
- **🎁 扭蛋 Gacha**：花 3🪙 扭一次，胶囊颜色代表稀有度（N 60% / R 27% / SR 10% / SSR 3%），10 抽保底 SR+。
- **🃏 单词卡 Word card**：emoji、汉字 + 按声调着色的拼音、英文释义、例句、中文朗读（TTS）。
- **📚 图鉴 Collection**：52 个词，8 个类别，未收集的显示剪影。
- **✏️ 练习 Quiz**：看字选义 / 看图选字 / 听音选字 / 看字选拼音，答对赚金币。

## 运行 Run
直接用浏览器打开 `index.html` 即可（单文件，无依赖）。进度保存在浏览器 localStorage。

## 添加单词 Add words
编辑 `index.html` 中的 `W` 数组，格式：
```js
['汉字','pīn yīn(按音节空格)','English','🙂','类别',稀有度1-4,'例句。','Example.'],
```
