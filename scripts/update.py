#!/usr/bin/env python3
"""从上游名单更新流媒体广告域名，并同步生成三种格式。

ads-streaming.yaml 是唯一数据源，另外两个文件由它生成。
任何检查不通过都会直接退出，不写文件。
"""
import datetime
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YAML = ROOT / "ads-streaming.yaml"
MODULE = ROOT / "ads-video.sgmodule"
LIST = ROOT / "ads-video.list"
EXCLUDE = ROOT / "scripts" / "exclude.txt"
STATUS = ROOT / "last-check.txt"

# 名称: (地址, 最少域名数)。数量过少说明下载不完整或格式变了
UPSTREAMS = {
    "anti-AD": ("https://raw.githubusercontent.com/privacy-protection-tools/anti-AD/master/anti-ad-domains.txt", 50000),
    "AWAvenue": ("https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Surge-RULE-SET.list", 500),
    "fmz200": ("https://raw.githubusercontent.com/fmz200/wool_scripts/main/Loon/rule/rejectAd.list", 1000),
}

# 分组标题里的关键字: 该平台的主域名
PLATFORMS = {
    "爱奇艺": ["iqiyi.com", "qiyi.com", "qy.net", "ptqy.gitv.tv"],
    "优酷": ["youku.com", "ykimg.com", "cp31.ott.cibntv.net"],
    "腾讯视频": ["video.qq.com", "l.qq.com", "aiseet.atianqi.com", "cp81.ott.cibntv.net"],
    "芒果": ["mgtv.com", "hunantv.com"],
}

# 新域名的某一段必须像广告或统计，避免把登录、播放、弹幕接口带进来
AD_LABEL = re.compile(
    r"^(ads?\d*|ad[a-z]?-.+|.+-ads?|adx.*|adv|advert.*|adss|adash.*|adstat.*|guanggao.*|ykad.*|"
    r"atm|cupid|afp|live[a-z]?|t-l|news-l|omgmta|[bm]trace|splash.*|"
    r".*log|logs?|stat|statis|track(er|ing)?|da)$"
)
AD_PARENT = ("l.qq.com",)  # 整个父域名都是广告系统
UNSAFE_LABEL = re.compile(
    r"passport|login|account|auth|vip|pay|danmu|policy|config|cache|cdn|vod|titan|"
    r"^(www|m|api|play|v|vali.*|store|search|pic|img.*|res|static.*)$"
)

# 正常使用要用到的域名，任何规则都不能盖住它们
PROTECTED = """
www.iqiyi.com m.iqiyi.com passport.iqiyi.com cache.video.iqiyi.com iface2.iqiyi.com
pcw-api.iqiyi.com data.video.iqiyi.com www.qiyi.com data.video.qiyi.com
www.youku.com v.youku.com acs.youku.com ups.youku.com vali.cp31.ott.cibntv.net
account.youku.com service.danmu.youku.com m.ykimg.com r1.ykimg.com
v.qq.com video.qq.com vd.video.qq.com vv.video.qq.com h5vv.video.qq.com
access.video.qq.com pbaccess.video.qq.com puui.qpic.cn vm.gtimg.cn i.gtimg.cn
www.mgtv.com pcweb.api.mgtv.com mobile.api.mgtv.com v.api.mgtv.com
pcvideoaliyun.titan.mgtv.com www.hunantv.com
""".split()

MAX_CHANGES = 10
MAX_TOTAL = 200
DOMAIN = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$")


def under(domain, parent):
    return domain == parent or domain.endswith("." + parent)


def covered(domain, rules):
    return any(under(domain, r) for r in rules)


def fetch(url, attempts=3):
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "adblock-rules-updater"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8")
        except OSError:
            if i == attempts - 1:
                raise
            time.sleep(3 * (i + 1))


def parse_upstream(text):
    domains = set()
    for line in text.splitlines():
        line = line.strip().lower()
        if not line or line[0] in "#!":
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 1:
            value = parts[0]
        elif parts[0] in ("domain", "domain-suffix"):
            value = parts[1]
        else:
            continue
        if DOMAIN.match(value):
            domains.add(value)
    return domains


def load_upstreams():
    result = {}
    for name, (url, minimum) in UPSTREAMS.items():
        domains = parse_upstream(fetch(url))
        if len(domains) < minimum:
            sys.exit(f"{name} 只有 {len(domains)} 个域名，少于 {minimum}，停止更新")
        result[name] = domains
    return result


def resolves(domain):
    """能解析返回 True；查不到或查询失败都返回 False，本次不加入。"""
    query = urllib.parse.urlencode({"name": domain, "type": "A"})
    for server in ("https://dns.google/resolve?", "https://cloudflare-dns.com/dns-query?"):
        try:
            req = urllib.request.Request(server + query, headers={"Accept": "application/dns-json"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.load(resp)
            # type 1 是 A 记录
            if any(a.get("type") == 1 and a.get("data") not in ("0.0.0.0", "127.0.0.1")
                   for a in data.get("Answer", [])):
                return True
        except (OSError, ValueError):
            continue
    return False


def read_groups():
    groups = []
    for line in YAML.read_text().splitlines():
        line = line.strip()
        if line.startswith("# ----"):
            groups.append((line, []))
        elif line.startswith("- '+."):
            groups[-1][1].append(line[5:].rstrip("'"))
    return groups


def looks_like_ad(domain, base):
    labels = domain[: -len(base) - 1].split(".")
    if any(UNSAFE_LABEL.search(x) for x in labels):
        return False
    return base in AD_PARENT or any(AD_LABEL.match(x) for x in labels)


def plan(groups, upstreams, exclude, alive=resolves):
    """返回 (新增 {域名: 分组序号}, 删除 set)。"""
    current = {d for _, domains in groups for d in domains}
    everything = set().union(*upstreams.values())

    # 三份名单都不再收录，多半是上游发现误伤后撤掉的
    parents = {".".join(d.split(".")[i:]) for d in everything for i in range(d.count("."))}
    removed = {d for d in current if d not in parents and not covered_by_set(d, everything)}

    candidates = {}
    for index, (title, _) in enumerate(groups):
        bases = next((b for key, b in PLATFORMS.items() if key in title), [])
        for base in bases:
            for domain in everything:
                if (domain.endswith("." + base)
                        and not covered(domain, current)
                        and not covered(domain, exclude)
                        and not any(under(p, domain) for p in PROTECTED)
                        and looks_like_ad(domain, base)):
                    candidates.setdefault(domain, index)
    # 父域名已在候选里时，不用再加子域名
    names = sorted(candidates)
    names = [d for d in names if not any(d != o and under(d, o) for o in names)]
    with ThreadPoolExecutor(8) as pool:
        ok = list(pool.map(alive, names))
    return {d: candidates[d] for d, good in zip(names, ok) if good}, removed


def covered_by_set(domain, rules):
    parts = domain.split(".")
    return any(".".join(parts[i:]) in rules for i in range(len(parts) - 1))


def validate(groups, added, removed):
    if len(added) > MAX_CHANGES or len(removed) > MAX_CHANGES:
        sys.exit(f"变化过大：新增 {len(added)}，删除 {len(removed)}，上限各 {MAX_CHANGES}，停止更新")
    domains = [d for _, ds in groups for d in ds]
    if len(domains) != len(set(domains)):
        sys.exit("规则里有重复域名")
    if not all(DOMAIN.match(d) for d in domains):
        sys.exit("规则里有格式不对的域名")
    if len(domains) > MAX_TOTAL or any(not ds for _, ds in groups):
        sys.exit("规则总数异常，或某个分组变空")
    hit = [p for p in PROTECTED if covered(p, domains)]
    if hit:
        sys.exit(f"规则会影响正常域名：{hit}")


def write_file(path, body):
    text = path.read_text()
    start = re.search(r"^ *# ----", text, re.M).start()
    path.write_text(text[:start] + body)


def write_all(groups):
    def render(title, rule):
        return "".join(title(t) + "".join(rule(d) for d in ds) for t, ds in groups)

    write_file(YAML, render(lambda t: f"  {t}\n", lambda d: f"  - '+.{d}'\n"))
    write_file(MODULE, render(lambda t: f"{t}\n", lambda d: f"DOMAIN-SUFFIX,{d},REJECT\n"))
    write_file(LIST, render(lambda t: f"{t}\n", lambda d: f"DOMAIN-SUFFIX,{d}\n"))


def main():
    groups = read_groups()
    exclude = {x.strip() for x in EXCLUDE.read_text().splitlines()
               if x.strip() and not x.startswith("#")}
    added, removed = plan(groups, load_upstreams(), exclude)
    groups = [(title, [d for d in ds if d not in removed] + [d for d, i in added.items() if i == n])
              for n, (title, ds) in enumerate(groups)]
    validate(groups, added, removed)
    write_all(groups)

    total = sum(len(ds) for _, ds in groups)
    lines = [f"检查日期：{datetime.date.today()}", f"规则总数：{total}",
             f"新增：{', '.join(added) or '无'}", f"删除：{', '.join(sorted(removed)) or '无'}"]
    STATUS.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
