# adblock-rules

爱奇艺、优酷、腾讯视频、芒果 TV 的广告域名规则集，包括手机端和电视端。只按域名拦截，不解密流量。另有一个处理 B 站和小红书的 Shadowrocket 模块 `ads-lite.sgmodule`，它需要解密这两个 app 的部分接口。

## Clash / mihomo / OpenClash

```yaml
rule-providers:
  ads-streaming:
    type: http
    behavior: domain
    format: yaml
    url: https://fastly.jsdelivr.net/gh/melon95/adblock-rules@main/ads-streaming.yaml
    path: ./rule_provider/ads-streaming.yaml
    interval: 86400

rules:
- RULE-SET,ads-streaming,REJECT
```

## Shadowrocket

用下面的地址添加模块，并在设置里打开模块的自动后台更新：

```
https://fastly.jsdelivr.net/gh/melon95/adblock-rules@main/ads-video.sgmodule
```

不想用模块时，也可以在配置的 `[Rule]` 段靠前位置加一行，两种方式选一种：

```
RULE-SET,https://fastly.jsdelivr.net/gh/melon95/adblock-rules@main/ads-video.list,REJECT
```

B 站和小红书的开屏广告用另一个模块，需要开启 HTTPS 解密并信任证书：

```
https://fastly.jsdelivr.net/gh/melon95/adblock-rules@main/ads-lite.sgmodule
```

## 说明

广告和正片共用同一个域名时拦不住，片头也可能变成黑屏倒计时。某个平台无法播放时，删掉 `ads-streaming.yaml`、`ads-video.sgmodule` 和 `ads-video.list` 里对应的一段。

## 来源与许可

域名整理自 [anti-AD](https://github.com/privacy-protection-tools/anti-AD)（MIT）、[AWAvenue-Ads-Rule](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)（GPL-3.0）、[fmz200/wool_scripts](https://github.com/fmz200/wool_scripts)（GPL-3.0），已去掉失效域名和会影响正常使用的域名。`ads-lite.sgmodule` 的思路参考见文件开头。本仓库使用 GPL-3.0 许可。
