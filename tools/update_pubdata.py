"""PACHINKO NAVIGATOR の公開データ(index.html 内の <script id="pubdata">)を置き換える。

使い方: python3 -I tools/update_pubdata.py <gzip+Base64 のデータを書いたファイル>
データを検証し、問題があれば index.html を変えずに終了コード 1 で終わる。
"""
import base64, gzip, json, re, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
PAT = re.compile(r'(<script id="pubdata" type="application/json">)(.*?)(</script>)', re.S)
FORM_OK = re.compile(r'^https://(docs\.google\.com/forms/|forms\.gle/)')


def fail(msg):
    print("NG:", msg)
    sys.exit(1)


def main():
    if len(sys.argv) != 2:
        fail("データのファイルを1つ指定してください")
    text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
    b64 = re.sub(r"\s+", "", text)
    if not re.fullmatch(r"[A-Za-z0-9+/=]+", b64) or len(b64) > 200_000:
        fail("Base64 として読めません")
    try:
        raw = gzip.decompress(base64.b64decode(b64))
    except Exception as e:
        fail(f"展開できません: {e}")
    if len(raw) > 3_000_000:
        fail("データが大きすぎます")
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as e:
        fail(f"JSON として読めません: {e}")
    if not isinstance(data, dict) or data.get("v") != 1 or not isinstance(data.get("machines"), list):
        fail("公開データの形ではありません")
    names = []
    for x in data["machines"]:
        if not isinstance(x, dict) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(x.get("id", ""))) or not isinstance(x.get("json"), str):
            fail("機種の形が正しくありません")
        try:
            m = json.loads(x["json"])
        except Exception:
            fail(f"機種 {x['id']} のデータが読めません")
        if not isinstance(m, dict) or not isinstance(m.get("nodes"), dict) or not isinstance(m.get("order"), list):
            fail(f"機種 {x['id']} に必要な項目がありません")
        names.append(str(m.get("name", x["id"])))
    url = data.get("formUrl") or ""
    if url and not FORM_OK.match(url):
        fail("リクエストフォームのURLが Google フォームではありません")
    clean = {"v": 1, "machines": [{"id": x["id"], "json": x["json"]} for x in data["machines"]],
             "formUrl": url, "updatedAt": data.get("updatedAt") if isinstance(data.get("updatedAt"), (int, float)) else 0}
    payload = json.dumps(clean, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = INDEX.read_text(encoding="utf-8")
    # 最初に出てくるものが本物のデータ(後ろのスクリプト内にも同じ文字列があるため1か所だけ置き換える)
    mm0 = PAT.search(html)
    if not mm0 or not mm0.group(2).lstrip().startswith("{"):
        fail("index.html に公開データの場所が見つかりません")
    new = html[:mm0.start(2)] + payload + html[mm0.end(2):]
    if new == html:
        print("変更なし:", " / ".join(names))
        return
    INDEX.write_text(new, encoding="utf-8")
    print("更新:", " / ".join(names))


if __name__ == "__main__":
    main()
