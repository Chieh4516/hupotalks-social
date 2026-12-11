#!/usr/bin/env python3
"""
琥珀漫談 YouTube 每日快照 yt_daily.py（2026-12-11）

在 GitHub Actions 上跑：讀頻道與「已公開」影片的公開數字，存到 data/yt_daily.json（一天一筆，同一天重跑會覆蓋當天）。
私人、排程中、不公開的影片整支略過，不寫標題也不寫 ID（repo 是公開的，避免下一集提早曝光）。
只存訂閱數、總觀看、影片數與每支公開影片的觀看／按讚／留言；不碰 Analytics（留存、點閱率、收益）。
授權沿用 yt_comment.py 的 YT_TOKEN_JSON（GitHub Secret），程式不印權杖。只用 Python 標準函式庫。
用法：python yt_daily.py
"""
import json
from datetime import datetime
from pathlib import Path

from yt_comment import access_token, yt   # yt_comment 的 main() 有 __name__ 保護，import 不會發留言

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "yt_daily.json"
KEEP_DAYS = 180


def main():
    tok = access_token()
    ch = yt("GET", "channels", tok, {"part": "statistics,contentDetails", "mine": "true"})["items"][0]
    st, uploads = ch["statistics"], ch["contentDetails"]["relatedPlaylists"]["uploads"]

    ids, page = [], None
    while True:
        p = {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}
        if page:
            p["pageToken"] = page
        r = yt("GET", "playlistItems", tok, p)
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break

    videos = {}
    for k in range(0, len(ids), 50):
        r = yt("GET", "videos", tok, {"part": "snippet,statistics,status,contentDetails",
                                      "id": ",".join(ids[k:k + 50])})
        for v in r.get("items", []):
            if v["status"].get("privacyStatus") != "public":
                continue                      # 私人／排程中／不公開：整支略過
            s = v.get("statistics", {})
            videos[v["id"]] = {
                "title": v["snippet"]["title"],
                "published": v["snippet"]["publishedAt"],
                "duration": v["contentDetails"]["duration"],
                "views": int(s.get("viewCount", 0)),
                "likes": int(s.get("likeCount", 0)),
                "comments": int(s.get("commentCount", 0)),
            }

    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    day = datetime.now().strftime("%Y-%m-%d")       # workflow 設 TZ=Asia/Taipei
    data[day] = {
        "at": datetime.now().isoformat(timespec="minutes"),
        "subscribers": int(st.get("subscriberCount", 0)),   # API 會四捨五入（約數）
        "views": int(st.get("viewCount", 0)),
        "public_videos": len(videos),
        "videos": videos,
    }
    for d in sorted(data)[:-KEEP_DAYS]:
        del data[d]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"✅ {day}：訂閱 {data[day]['subscribers']}，公開影片 {len(videos)} 支")


if __name__ == "__main__":
    main()
