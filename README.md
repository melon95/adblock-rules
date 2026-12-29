# adblock-rules

爱奇艺、优酷、腾讯视频、芒果 TV 的广告域名规则集，包括手机端和电视端。只按域名拦截，不解密流量。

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

用下面的地址添加模块，规则列表 `ads-streaming.list` 会由模块引用：

```
https://fastly.jsdelivr.net/gh/melon95/adblock-rules@main/ads-streaming.sgmodule
```

## 说明

广告和正片共用同一个域名时拦不住，片头也可能变成黑屏倒计时。某个平台无法播放时，删掉 `ads-streaming.yaml` 和 `ads-streaming.list` 里对应的一段。

## 来源与许可

域名整理自 [anti-AD](https://github.com/privacy-protection-tools/anti-AD)（MIT）、[AWAvenue-Ads-Rule](https://github.com/TG-Twilight/AWAvenue-Ads-Rule)（GPL-3.0）、[fmz200/wool_scripts](https://github.com/fmz200/wool_scripts)（GPL-3.0），已去掉失效域名和会影响正常使用的域名。本仓库使用 GPL-3.0 许可。
