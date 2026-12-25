from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app")
data = root / "data/OfficialLotteryDataSources.kt"
home = root / "ui/screens/HomeScreen.kt"
sync = root / "data/local/DrawSyncRepository.kt"
tests = Path("dual_source/DUAL_AI_V1.0_Android/app/src/androidTest/java/com/dualai/app/DeviceTest.kt")

def replace_required(path: Path, old: str, new: str, label: str):
    content = path.read_text(encoding="utf-8")
    if new in content:
        return
    if old not in content:
        raise SystemExit(label + ": expected source anchor not found in " + str(path))
    path.write_text(content.replace(old, new, 1), encoding="utf-8")

# The source adapters are also used by optional background sync, not only manual refresh.
replace_required(
    data,
    '/** Website JSON endpoints, not documented public developer APIs. Requests are low-frequency and user-triggered. */',
    '/** Website JSON endpoints, not documented public developer APIs. Requests are low-frequency and run only on manual refresh or when the user enables background sync. */',
    "accurate network request behavior"
)
replace_required(
    home,
    '数据来源为官方网站当前使用的网页接口，并非有公开SLA的开发者API；仅手动低频请求，网络失败时继续使用本地缓存。',
    '数据来源为官方网站当前使用的网页接口，并非有公开SLA的开发者API；手动更新按需请求，后台自动更新可在设置中关闭；网络失败时继续使用本地缓存。',
    "accurate sync disclosure in home screen"
)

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

# CWL session bootstrap: mobile-compatible headers and explicit response diagnostics.
replace_required(
    data,
    '''    private fun fetchSessionCookie(): String {
        val connection = (URL(pageUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"; connectTimeout = 12_000; readTimeout = 12_000
            setRequestProperty("User-Agent", USER_AGENT); setRequestProperty("Accept", "text/html,*/*")
        }
        return try {
            connection.inputStream.use { input -> while (input.read() != -1) { /* drain homepage response */ } }
            connection.headerFields["Set-Cookie"].orEmpty().mapNotNull { it.substringBefore(';').takeIf(String::isNotBlank) }.joinToString("; ")
        } finally { connection.disconnect() }
    }
''',
    '''    private fun fetchSessionCookie(): String {
        val connection = (URL(pageUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"; connectTimeout = 15_000; readTimeout = 15_000; instanceFollowRedirects = true
            setRequestProperty("User-Agent", USER_AGENT)
            setRequestProperty("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
            setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
            setRequestProperty("Referer", "https://www.cwl.gov.cn/")
            setRequestProperty("Connection", "keep-alive")
        }
        return try {
            val code = connection.responseCode
            if (code !in 200..299) {
                val preview = connection.errorStream?.use { stream ->
                    val bytes = ByteArray(256)
                    val count = stream.read(bytes)
                    if (count > 0) String(bytes, 0, count, Charsets.UTF_8) else ""
                }.orEmpty()
                error("中国福彩网会话页 HTTP " + code + ": " + preview.take(120))
            }
            connection.inputStream.use { input -> while (input.read() != -1) { /* drain homepage response */ } }
            connection.headerFields["Set-Cookie"].orEmpty().mapNotNull { it.substringBefore(';').takeIf(String::isNotBlank) }.joinToString("; ")
        } finally { connection.disconnect() }
    }
''',
    "CWL session bootstrap"
)

# CWL API requests carry the same session context plus XHR/language headers.
replace_required(
    data,
    '''            setRequestProperty("User-Agent", USER_AGENT); setRequestProperty("Accept", "application/json,text/plain,*/*")
            setRequestProperty("Referer", referer); if (cookie.isNotBlank()) setRequestProperty("Cookie", cookie)
''',
    '''            setRequestProperty("User-Agent", USER_AGENT); setRequestProperty("Accept", "application/json,text/plain,*/*")
            setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
            setRequestProperty("X-Requested-With", "XMLHttpRequest")
            setRequestProperty("Connection", "keep-alive")
            setRequestProperty("Referer", referer); if (cookie.isNotBlank()) setRequestProperty("Cookie", cookie)
''',
    "CWL API headers"
)
replace_required(
    data,
    '            require(code in 200..299) { "中国福彩网 HTTP $code" }\n',
    '            require(code in 200..299) { "中国福彩网 HTTP " + code + ": " + body.take(120) }\n',
    "CWL API diagnostics"
)

# Sporttery uses the mobile lottery portal as its referer; the official endpoint
# has returned HTTP 567 to the CI desktop referer.
replace_required(
    data,
    '''            setRequestProperty("User-Agent", USER_AGENT); setRequestProperty("Accept", "application/json,text/plain,*/*")
            setRequestProperty("Referer", "https://www.lottery.gov.cn/kj/kjlb.html?dlt")
''',
    '''            setRequestProperty("User-Agent", USER_AGENT); setRequestProperty("Accept", "application/json,text/plain,*/*")
            setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
            setRequestProperty("X-Requested-With", "XMLHttpRequest")
            setRequestProperty("Origin", "https://m.lottery.gov.cn")
            setRequestProperty("Referer", "https://m.lottery.gov.cn/")
''',
    "Sporttery mobile headers"
)
replace_required(
    data,
    '            require(code in 200..299) { "体彩官网 HTTP $code" }\n',
    '            require(code in 200..299) { "体彩官网 HTTP " + code + ": " + body.take(120) }\n',
    "Sporttery diagnostics"
)

worker = root / "data/DrawSyncWorker.kt"
replace_required(
    worker,
    '''        val primaryReachable = results.allIndexed { index, report ->
            val policy = if (LotteryGame.entries[index] == LotteryGame.SSQ) DefaultDrawSourceRegistry.ssqPolicy else DefaultDrawSourceRegistry.dltPolicy
            report.sourceHealth.any { it.sourceId in policy.officialPrimarySourceIds && it.reachable }
        }
        val hasAcceptedData = results.all { it.reconciliation.accepted.isNotEmpty() }
        if (primaryReachable && hasAcceptedData) Result.success() else Result.retry()
''',
    '''        // A confirmed two-provider backup quorum is a successful sync even when the official
        // website is temporarily unreachable. Retry only when at least one game has no accepted data.
        val hasAcceptedData = results.all { it.reconciliation.accepted.isNotEmpty() }
        if (hasAcceptedData) Result.success() else Result.retry()
''',
    "background sync accepts verified backup quorum"
)

# The status message must describe which source was actually accepted, not merely reachable.
replace_required(
    sync,
    '''        val primaryReachable = report.sourceHealth.any { it.sourceId in when (game) {
            LotteryGame.SSQ -> com.dualai.app.data.DefaultDrawSourceRegistry.ssqPolicy.officialPrimarySourceIds
            LotteryGame.DLT -> com.dualai.app.data.DefaultDrawSourceRegistry.dltPolicy.officialPrimarySourceIds
        } && it.reachable }
''',
    '''        val primaryAccepted = report.reconciliation.decisions.any { it.status == DrawIssueStatus.OFFICIAL_PRIMARY }
''',
    "primary source acceptance status"
)
replace_required(
    sync,
    '            append(when { !successful -> "未获得可用数据，保留历史记录"; primaryReachable -> "主源更新成功"; else -> "主源不可用，采用双备用源一致的结果" })\n',
    '            append(when { !successful -> "未获得可用数据，保留历史记录"; primaryAccepted -> "主源核验更新成功"; else -> "主源未采纳，采用双备用源一致的结果" })\n',
    "primary source status wording"
)

# Accept a verified source quorum when online; explicitly verify safe offline behavior when DNS/network is unavailable.
replace_required(
    tests,
    '                check(report.sourceHealth.size==3)\n                check(report.reconciliation.accepted.all',
    '                check(report.sourceHealth.size==3)\n                val anyReachable = report.sourceHealth.any { it.reachable }\n                if (anyReachable) {\n                    check(report.reconciliation.accepted.isNotEmpty()) { "Reachable sources returned no independently verified rows for " + game.name + ": " + msg }\n                } else {\n                    check(report.reconciliation.accepted.isEmpty())\n                    check(report.sourceHealth.all { !it.reachable && !it.lastError.isNullOrBlank() })\n                    android.util.Log.i("DualSource", "NETWORK_OFFLINE " + game.name + " - local history must remain available")\n                }\n                check(report.reconciliation.accepted.all',
    "network reconciliation must be non-empty"
)


# Separate-provider agreement is a useful cross-check, but does not prove that the providers
# obtain their records from independent upstream feeds. Keep that limitation visible.
reconcile = root / "data/DrawReconciliation.kt"
backup_data = root / "data/FiveHundredBackupDataSource.kt"
unit_tests = Path("dual_source/DUAL_AI_V1.0_Android/app/src/test/java/com/dualai/app/data/DrawReconcilerTest.kt")
replace_required(
    reconcile,
    '/** Conflicting issue data is quarantined. A backup-only record needs independent source agreement. */',
    '/** Conflicting issue data is quarantined. Backup-only records require agreement between distinct operators; upstream independence is not implied. */',
    "backup-only source provenance"
)
replace_required(
    reconcile,
    '/** Two URLs operated by the same provider count as one source, not two independent confirmations. */',
    '/** Endpoints are grouped by operator for cross-check; different operators do not prove upstream data independence. */',
    "source provenance disclaimer"
)
replace_required(
    reconcile,
    '''            val independentSources = rows.map { it.source }.distinct().sorted()
            val hasOfficialPrimary = independentSources.any { it in policy.officialPrimarySourceIds }
            val independentGroups = independentSources.map { policy.independenceGroupBySource[it] ?: it }.distinct()
            val confirmed = hasOfficialPrimary || independentGroups.size >= 2
''',
    '''            val sourceIds = rows.map { it.source }.distinct().sorted()
            val hasOfficialPrimary = sourceIds.any { it in policy.officialPrimarySourceIds }
            val providerGroups = sourceIds.map { policy.independenceGroupBySource[it] ?: it }.distinct()
            val confirmed = hasOfficialPrimary || providerGroups.size >= 2
''',
    "source provider grouping"
)
replace_required(
    reconcile,
    '                verified = true, confirmedBy = independentSources.joinToString(",")\n',
    '                verified = true, confirmedBy = sourceIds.joinToString(",")\n',
    "confirmed source identifiers"
)
replace_required(
    reconcile,
    '    val independenceGroupBySource: Map<String, String> = emptyMap()',
    '    val providerGroupBySource: Map<String, String> = emptyMap()',
    "rename source independence map to provider map"
)
replace_required(
    reconcile,
    'policy.independenceGroupBySource[it]',
    'policy.providerGroupBySource[it]',
    "use provider grouping map"
)
backup_content = backup_data.read_text(encoding="utf-8")
if "independenceGroupBySource = mapOf(" in backup_content:
    backup_content = backup_content.replace("independenceGroupBySource = mapOf(", "providerGroupBySource = mapOf(")
    backup_data.write_text(backup_content, encoding="utf-8")
elif "providerGroupBySource = mapOf(" not in backup_content:
    raise SystemExit("default source provider grouping: expected source anchor not found in " + str(backup_data))
replace_required(
    reconcile,
    '                chosen, "已通过${independentGroups.size}个独立来源组核验"\n',
    '                chosen, if (hasOfficialPrimary) "官方主源通过期号、日期、号码和摘要校验；备用来源对照另行记录" else "已通过${providerGroups.size}个不同来源运营方交叉核对；上游独立性尚未验证"\n',
    "truthful cross-check detail"
)
replace_required(
    unit_tests,
    '@Test fun independentBackupsMustAgree() {',
    '@Test fun distinctBackupProvidersMustAgreeWithoutClaimingIndependentUpstream() {',
    "backup provider test name"
)
replace_required(
    unit_tests,
    '        assertEquals("backup-a,backup-b", result.accepted.single().confirmedBy)\n',
    '        assertEquals("backup-a,backup-b", result.accepted.single().confirmedBy)\n        assertTrue(result.decisions.single().detail.contains("上游独立性尚未验证"))\n',
    "backup provider provenance assertion"
)
replace_required(
    tests,
    'Reachable sources returned no independently verified rows for ',
    'Reachable sources returned no cross-checked rows from distinct providers for ',
    "network quorum wording"
)

print("Lottery source patch applied: 17500 feeds, CWL session/API headers, Sporttery mobile headers, explicit HTTP diagnostics, truthful source status, and online quorum checks, and offline-safe background synchronization.")
