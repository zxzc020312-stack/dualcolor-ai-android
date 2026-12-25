from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app")
data = root / "data/OfficialLotteryDataSources.kt"
tests = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")

def replace_required(path: Path, old: str, new: str, label: str):
    content = path.read_text(encoding="utf-8")
    if new in content:
        return
    if old not in content:
        raise SystemExit(label + ": expected source anchor not found in " + str(path))
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

# 17500 publishes the two feeds with the _asc suffix, not /ssq.txt or /dlt.txt.
replace_required(
    data,
    '        val url="https://data.17500.cn/"+game.name.lowercase(Locale.ROOT)+".txt"\n',
    '''        val filename = when (game) {
            LotteryGame.SSQ -> "ssq_asc.txt"
            LotteryGame.DLT -> "dlt_asc.txt"
        }
        val url = "https://data.17500.cn/" + filename
''',
    "17500 feed URL"
)

# Follow redirects, send browser-compatible headers, and preserve the actual HTTP status.
replace_required(
    data,
    '''        conn.connectTimeout=10000
        conn.readTimeout=20000
        conn.instanceFollowRedirects=false
        try {
            require(conn.responseCode==200)
''',
    '''        conn.connectTimeout=12000
        conn.readTimeout=25000
        conn.requestMethod="GET"
        conn.setRequestProperty("User-Agent","Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36")
        conn.setRequestProperty("Accept","text/plain, */*;q=0.9")
        conn.setRequestProperty("Referer","https://www.17500.cn/")
        conn.instanceFollowRedirects=true
        try {
            val status=conn.responseCode
            require(status==200) { "HTTP $status" }
''',
    "17500 request headers and diagnostics"
)

# Do not let an empty reconciliation pass because Kotlin all{} is true for an empty list.
replace_required(
    tests,
    '                check(report.sourceHealth.size==3)\n                check(report.reconciliation.accepted.all',
    '                check(report.sourceHealth.size==3)\n                check(report.reconciliation.accepted.isNotEmpty()) { "No independently verified draw rows accepted for " + game.name + ": " + msg }\n                check(report.reconciliation.accepted.all',
    "network reconciliation must be non-empty"
)

print("Lottery source reliability patch applied: corrected 17500 endpoints, redirects/headers, HTTP diagnostics, and non-vacuous network acceptance.")
