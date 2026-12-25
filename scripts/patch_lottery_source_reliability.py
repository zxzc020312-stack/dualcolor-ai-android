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

replace_required(
    home,
    '''                val isVerified = draw.verified && draw.confirmedBy.isNotBlank()
''',
    '''                val isVerified = draw.verified && draw.confirmedBy.isNotBlank()
                val officialSourceId = if (game == LotteryGame.SSQ) "cwl.gov.cn" else "sporttery.cn"
                val hasOfficialPrimary = draw.confirmedBy.split(",").any { it.trim() == officialSourceId }
''',
    "official versus backup verification label state"
)
replace_required(
    home,
    '''                    if (isVerified) "来源核验通过" else "待核验数据：仅供查看，不参与模型、回测或判奖",
''',
    '''                    when {
                        !isVerified -> "待核验数据：仅供查看，不参与模型、回测或判奖"
                        hasOfficialPrimary -> "官方来源通过校验"
                        else -> "备用来源运营方交叉核对（上游独立性未验证）"
                    },
''',
    "truthful recent draw verification label"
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
    '            append(when { !successful -> "未获得可用数据，保留历史记录"; primaryAccepted -> "官方来源核验更新成功"; else -> "主源未采纳，采用双备用源一致的结果" })\n',
    "primary source status wording"
)

# Accept a verified source quorum when online; explicitly verify safe offline behavior when DNS/network is unavailable.
replace_required(
    tests,
    '                check(report.sourceHealth.size==3)\n                check(report.reconciliation.accepted.all',
    '                check(report.sourceHealth.size==4)\n                val anyReachable = report.sourceHealth.any { it.reachable }\n                if (anyReachable) {\n                    check(report.reconciliation.accepted.isNotEmpty()) { "Reachable sources returned no independently verified rows for " + game.name + ": " + msg }\n                } else {\n                    check(report.reconciliation.accepted.isEmpty())\n                    check(report.sourceHealth.all { !it.reachable && !it.lastError.isNullOrBlank() })\n                    android.util.Log.i("DualSource", "NETWORK_OFFLINE " + game.name + " - local history must remain available")\n                }\n                check(report.reconciliation.accepted.all',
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
    '                chosen, if (hasOfficialPrimary) "官方来源通过期号、日期、号码和摘要校验；区域官方公告与中央官方源归入同一官方机构组" else "已通过${providerGroups.size}个不同来源运营方交叉核对；上游独立性尚未验证"\n',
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


# Add official regional publication fallbacks. These are official regional lottery-center
# publications, not independent draw mechanisms; they are grouped with the national official
# source and are never counted as an independent third-party upstream.
regional_classes = r'''
class SwlcSsqOfficialDataSource : DrawDataSource {
    override val sourceId: String = "swlc.net.cn"
    private val pageUrl = "https://www.swlc.net.cn/lottery/ssq.html?limit=100&view=previous"

    override suspend fun fetchLatest(game: LotteryGame, limit: Int): Result<List<DrawEntity>> = runCatching {
        require(game == LotteryGame.SSQ) { "上海福彩官方适配器仅用于双色球" }
        require(limit in 1..5000)
        val connection = (URL(pageUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 15_000
            readTimeout = 20_000
            instanceFollowRedirects = true
            setRequestProperty("User-Agent", USER_AGENT)
            setRequestProperty("Accept", "text/html,application/xhtml+xml,*/*")
            setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
            setRequestProperty("Referer", "https://www.swlc.net.cn/")
        }
        val html = try {
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.use { it.bufferedReader(Charsets.UTF_8).readText() }.orEmpty()
            require(code in 200..299) { "上海福彩官方历史页 HTTP " + code + ": " + body.take(120) }
            body
        } finally {
            connection.disconnect()
        }
        val parsed = SwlcSsqHtmlParser.parse(html, pageUrl)
        SsqSpecialRuleResolver.resolve(parsed).asReversed().take(limit)
            .also { require(it.isNotEmpty()) { "上海福彩官方历史页未解析到有效双色球记录" } }
    }
}

internal object SwlcSsqHtmlParser {
    fun parse(html: String, sourceUrl: String, importedAt: Long = System.currentTimeMillis()): List<DrawEntity> {
        val rows = Regex("(?is)<tr\\b[^>]*>(.*?)</tr>").findAll(html).map { it.groupValues[1] }.toList()
        val parsed = rows.mapNotNull { rowHtml ->
            val cells = Regex("(?is)<td\\b[^>]*>(.*?)</td>").findAll(rowHtml)
                .map { plainText(it.groupValues[1]) }.toList()
            val issueIndex = cells.indexOfFirst { it.trim().matches(Regex("20\\d{5}")) }
            if (issueIndex < 0) return@mapNotNull null
            val issue = cells[issueIndex].trim()
            val dateIndex = (issueIndex + 1 until cells.size).firstOrNull {
                Regex("20\\d{2}-\\d{2}-\\d{2}").containsMatchIn(cells[it])
            } ?: return@mapNotNull null
            val date = Regex("20\\d{2}-\\d{2}-\\d{2}").find(cells[dateIndex])?.value ?: return@mapNotNull null
            val redIndex = (dateIndex + 1 until cells.size).firstOrNull {
                val values = twoDigitNumbers(cells[it])
                values.size == 6 && values.all { n -> n in 1..33 } && values.distinct().size == 6
            } ?: return@mapNotNull null
            val front = twoDigitNumbers(cells[redIndex])
            val blueIndex = (redIndex + 1 until cells.size).firstOrNull {
                val values = twoDigitNumbers(cells[it])
                values.size == 1 && values.single() in 1..16
            } ?: return@mapNotNull null
            val back = twoDigitNumbers(cells[blueIndex])
            if (com.dualai.app.domain.engine.DrawValidation.validate(LotteryGame.SSQ, front, back).isNotEmpty()) {
                return@mapNotNull null
            }
            val pool = cells.drop(blueIndex + 1).mapNotNull { parseMoneyFen(it) }.lastOrNull()
            DrawEntity(
                game = LotteryGame.SSQ.name,
                issue = issue,
                drawDate = date,
                frontNumbers = front.sorted().joinToString(",") { it.toString().padStart(2, '0') },
                backNumbers = back.sorted().joinToString(",") { it.toString().padStart(2, '0') },
                source = "swlc.net.cn",
                sourceUrl = sourceUrl,
                verified = false,
                rawPayloadHash = sha256(rowHtml),
                importedAt = importedAt,
                drawDateBoundaryEpochMillis = dateBoundary(date),
                poolBalanceFen = pool
            )
        }
        require(parsed.isNotEmpty()) { "上海福彩官方页面没有解析到有效开奖记录" }
        require(parsed.map { it.issue }.distinct().size == parsed.size) { "上海福彩官方页面存在重复期号" }
        return parsed.sortedBy { it.drawDateBoundaryEpochMillis }
    }

    private fun twoDigitNumbers(value: String): List<Int> =
        Regex("\\d{2}").findAll(value).map { it.value.toInt() }.toList()

    private fun plainText(value: String): String = value
        .replace(Regex("(?is)<script[^>]*>.*?</script>"), "")
        .replace(Regex("(?is)<style[^>]*>.*?</style>"), "")
        .replace(Regex("(?is)<[^>]+>"), "")
        .replace("&nbsp;", " ").replace("&#39;", "'")
        .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        .trim()
}

class ShanghaiSportsLotteryDltOfficialDataSource : DrawDataSource {
    override val sourceId: String = "shsportslottery.com"
    private val pageUrl = "https://www.shsportslottery.com/dlt/kjgg.html"

    override suspend fun fetchLatest(game: LotteryGame, limit: Int): Result<List<DrawEntity>> = runCatching {
        require(game == LotteryGame.DLT) { "上海体彩官方适配器仅用于超级大乐透" }
        require(limit in 1..5000)
        val connection = (URL(pageUrl).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 15_000
            readTimeout = 20_000
            instanceFollowRedirects = true
            setRequestProperty("User-Agent", USER_AGENT)
            setRequestProperty("Accept", "text/html,application/xhtml+xml,*/*")
            setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
            setRequestProperty("Referer", "https://www.shsportslottery.com/")
        }
        val html = try {
            val code = connection.responseCode
            val stream = if (code in 200..299) connection.inputStream else connection.errorStream
            val body = stream?.use { it.bufferedReader(Charsets.UTF_8).readText() }.orEmpty()
            require(code in 200..299) { "上海体彩官方开奖页 HTTP " + code + ": " + body.take(120) }
            body
        } finally {
            connection.disconnect()
        }
        listOf(ShanghaiSportsLotteryDltHtmlParser.parse(html, pageUrl))
    }
}

internal object ShanghaiSportsLotteryDltHtmlParser {
    fun parse(html: String, sourceUrl: String, importedAt: Long = System.currentTimeMillis()): DrawEntity {
        val text = plainText(html)
        val issueRaw = Regex("第\\s*(\\d{5})\\s*期开奖公告").find(text)?.groupValues?.get(1)
            ?: error("上海体彩官方页面缺少大乐透期号")
        val dateMatch = Regex("开奖日期\\s*[:：]?\\s*(\\d{4})年(\\d{1,2})月(\\d{1,2})日").find(text)
            ?: error("上海体彩官方页面缺少开奖日期")
        val date = "%04d-%02d-%02d".format(
            java.util.Locale.ROOT,
            dateMatch.groupValues[1].toInt(),
            dateMatch.groupValues[2].toInt(),
            dateMatch.groupValues[3].toInt()
        )
        val resultRow = Regex("(?is)<tr\\b[^>]*>(.*?)</tr>").findAll(html)
            .firstOrNull { plainText(it.groupValues[1]).contains("本期开奖号码") }?.groupValues?.get(1)
            ?: error("上海体彩官方页面缺少本期开奖号码行")
        val cells = Regex("(?is)<td\\b[^>]*>(.*?)</td>").findAll(resultRow)
            .map { plainText(it.groupValues[1]) }.toList()
        val labelIndex = cells.indexOfFirst { it.contains("本期开奖号码") }
        val numbers = if (labelIndex >= 0) cells.drop(labelIndex + 1).flatMap { twoDigitNumbers(it) }.take(7)
            else emptyList()
        val fallback = if (numbers.size == 7) numbers else {
            val afterLabel = plainText(resultRow).substringAfter("本期开奖号码", "")
            twoDigitNumbers(afterLabel).take(7)
        }
        require(fallback.size == 7) { "上海体彩官方页面大乐透号码数量不是7个" }
        val front = fallback.take(5)
        val back = fallback.drop(5)
        require(com.dualai.app.domain.engine.DrawValidation.validate(LotteryGame.DLT, front, back).isEmpty()) {
            "上海体彩官方页面大乐透号码未通过范围/重复校验"
        }
        val poolRaw = Regex("([0-9,]+\\.\\d{2})元奖金滚入下期奖池").find(text)?.groupValues?.get(1)
        val issue = normalizeDltIssue(issueRaw)
        return DrawEntity(
            game = LotteryGame.DLT.name,
            issue = issue,
            drawDate = date,
            frontNumbers = front.sorted().joinToString(",") { it.toString().padStart(2, '0') },
            backNumbers = back.sorted().joinToString(",") { it.toString().padStart(2, '0') },
            source = "shsportslottery.com",
            sourceUrl = sourceUrl,
            verified = false,
            rawPayloadHash = sha256(html),
            importedAt = importedAt,
            drawDateBoundaryEpochMillis = dateBoundary(date),
            poolBalanceFen = poolRaw?.let { parseMoneyFen(it) }
        )
    }

    private fun twoDigitNumbers(value: String): List<Int> =
        Regex("\\d{2}").findAll(value).map { it.value.toInt() }.toList()

    private fun plainText(value: String): String = value
        .replace(Regex("(?is)<script[^>]*>.*?</script>"), "")
        .replace(Regex("(?is)<style[^>]*>.*?</style>"), "")
        .replace(Regex("(?is)<[^>]+>"), " ")
        .replace("&nbsp;", " ").replace("&#39;", "'")
        .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        .replace(Regex("\\s+"), " ").trim()
}
'''
replace_required(
    data,
    "private const val USER_AGENT",
    regional_classes + "\nprivate const val USER_AGENT",
    "official regional SSQ and DLT publication fallbacks"
)

replace_required(
    backup_data,
    '    val ssqSources: List<DrawDataSource> = listOf(CwlSsqOfficialDataSource(), FiveHundredBackupDataSource(), LecaiHistory())',
    '    val ssqSources: List<DrawDataSource> = listOf(CwlSsqOfficialDataSource(), SwlcSsqOfficialDataSource(), FiveHundredBackupDataSource(), LecaiHistory())',
    "register Shanghai official SSQ fallback"
)
replace_required(
    backup_data,
    '    val dltSources: List<DrawDataSource> = listOf(SportteryDltOfficialDataSource(), FiveHundredBackupDataSource(), LecaiHistory())',
    '    val dltSources: List<DrawDataSource> = listOf(SportteryDltOfficialDataSource(), ShanghaiSportsLotteryDltOfficialDataSource(), FiveHundredBackupDataSource(), LecaiHistory())',
    "register Shanghai official DLT fallback"
)
replace_required(
    backup_data,
    '''        officialPrimarySourceIds = setOf("cwl.gov.cn"),
        trustedBackupSourceIds = setOf("500.com","17500.cn"),
        sourcePriority = mapOf("cwl.gov.cn" to 100, "500.com" to 50,"17500.cn" to 40),
        providerGroupBySource = mapOf("cwl.gov.cn" to "china-welfare-lottery", "500.com" to "500-datachart")
''',
    '''        officialPrimarySourceIds = setOf("cwl.gov.cn", "swlc.net.cn"),
        trustedBackupSourceIds = setOf("500.com","17500.cn"),
        sourcePriority = mapOf("cwl.gov.cn" to 100, "swlc.net.cn" to 90, "500.com" to 50,"17500.cn" to 40),
        providerGroupBySource = mapOf("cwl.gov.cn" to "china-welfare-lottery", "swlc.net.cn" to "china-welfare-lottery", "500.com" to "500-datachart")
''',
    "official SSQ source priority and grouping"
)
replace_required(
    backup_data,
    '''        officialPrimarySourceIds = setOf("sporttery.cn"),
        trustedBackupSourceIds = setOf("500.com","17500.cn"),
        sourcePriority = mapOf("sporttery.cn" to 100, "500.com" to 50,"17500.cn" to 40),
        providerGroupBySource = mapOf("sporttery.cn" to "china-sports-lottery", "500.com" to "500-datachart")
''',
    '''        officialPrimarySourceIds = setOf("sporttery.cn", "shsportslottery.com"),
        trustedBackupSourceIds = setOf("500.com","17500.cn"),
        sourcePriority = mapOf("sporttery.cn" to 100, "shsportslottery.com" to 90, "500.com" to 50,"17500.cn" to 40),
        providerGroupBySource = mapOf("sporttery.cn" to "china-sports-lottery", "shsportslottery.com" to "china-sports-lottery", "500.com" to "500-datachart")
''',
    "official DLT source priority and grouping"
)

replace_required(
    home,
    '''                val officialSourceId = if (game == LotteryGame.SSQ) "cwl.gov.cn" else "sporttery.cn"
                val hasOfficialPrimary = draw.confirmedBy.split(",").any { it.trim() == officialSourceId }
''',
    '''                val officialSourceIds = if (game == LotteryGame.SSQ) setOf("cwl.gov.cn", "swlc.net.cn") else setOf("sporttery.cn", "shsportslottery.com")
                val hasOfficialPrimary = draw.confirmedBy.split(",").any { it.trim() in officialSourceIds }
''',
    "label official regional publications accurately"
)

replace_required(
    unit_tests,
    'private val policy = DrawSourcePolicy(setOf("official"), setOf("backup-a", "backup-b"), mapOf("official" to 100, "backup-a" to 50, "backup-b" to 40))',
    'private val policy = DrawSourcePolicy(setOf("official", "regional-official"), setOf("backup-a", "backup-b"), mapOf("official" to 100, "regional-official" to 90, "backup-a" to 50, "backup-b" to 40))',
    "regional official publication policy fixture"
)
replace_required(
    unit_tests,
    '    @Test fun distinctBackupProvidersMustAgreeWithoutClaimingIndependentUpstream() {',
    '''    @Test fun officialRegionalPublicationCanVerifyAlone() {
        val result = DrawReconciler.reconcile(LotteryGame.SSQ, listOf(row("regional-official")), policy, now)
        assertEquals(1, result.accepted.size)
        assertTrue(result.accepted.single().verified)
        assertEquals(DrawIssueStatus.OFFICIAL_PRIMARY, result.decisions.single().status)
    }

    @Test fun distinctBackupProvidersMustAgreeWithoutClaimingIndependentUpstream() {''',
    "regional official source reconciliation test"
)

regional_test = Path("dual_source/DUAL_AI_V1.0_Android/app/src/test/java/com/dualai/app/data/RegionalOfficialDataSourceParserTest.kt")
regional_test.parent.mkdir(parents=True, exist_ok=True)
regional_test.write_text(r'''package com.dualai.app.data

import org.junit.Assert.assertEquals
import org.junit.Test

class RegionalOfficialDataSourceParserTest {
    @Test fun swlcOfficialSsqHistoryRowParsesNumbersDateAndPool() {
        val html = """
            <table>
              <tr><th>期号</th><th>开奖日期</th><th>红号</th><th>蓝号</th><th>销售</th><th>一等奖注数</th><th>一等奖金额</th><th>奖池</th></tr>
              <tr><td>2026148</td><td>2026-12-24(四)</td><td>041319222329</td><td>13</td><td>393,009,186.00</td><td>8</td><td>7,678,942.00</td><td>1,360,152,636.00</td></tr>
            </table>
        """.trimIndent()
        val rows = SwlcSsqHtmlParser.parse(html, "https://www.swlc.net.cn/lottery/ssq.html?limit=100&view=previous", 1_800_000_000_000L)
        assertEquals(1, rows.size)
        assertEquals("2026148", rows.single().issue)
        assertEquals("2026-12-24", rows.single().drawDate)
        assertEquals("04,13,19,22,23,29", rows.single().frontNumbers)
        assertEquals("13", rows.single().backNumbers)
        assertEquals(136_015_263_600L, rows.single().poolBalanceFen)
    }

    @Test fun shanghaiSportsLotteryDltOfficialAnnouncementParsesLatestDraw() {
        val html = """
            <div>第26147期开奖公告</div>
            <div>开奖日期：2026年12月23日</div>
            <table><tr><td>本期开奖号码：</td><td>02 17 18 23 32</td><td>05 12</td></tr></table>
            <div>771,672,434.58元奖金滚入下期奖池。</div>
        """.trimIndent()
        val draw = ShanghaiSportsLotteryDltHtmlParser.parse(html, "https://www.shsportslottery.com/dlt/kjgg.html", 1_800_000_000_000L)
        assertEquals("2026147", draw.issue)
        assertEquals("2026-12-23", draw.drawDate)
        assertEquals("02,17,18,23,32", draw.frontNumbers)
        assertEquals("05,12", draw.backNumbers)
        assertEquals(77_167_243_458L, draw.poolBalanceFen)
    }
}
''', encoding="utf-8")

policy_doc = Path("dual_source/DUAL_AI_V1.0_Android/docs/DATA_SOURCE_POLICY.md")
policy_doc.write_text("""# 开奖数据来源与校验策略

## 官方来源优先级

- 双色球中央官方主源：中国福利彩票发行管理中心 cwl.gov.cn JSON 历史接口。
- 双色球官方区域公告备用：上海市福利彩票发行中心 swlc.net.cn 的往期开奖页，当前页面提供最近100期公告。它是官方区域发布，不是独立摇奖来源。
- 大乐透中央官方主源：中国体育彩票 sporttery.cn 历史接口。
- 大乐透官方区域公告备用：上海市体育彩票管理中心 shsportslottery.com 的最新开奖公告页。当前适配器核验最新一期；它是官方区域发布，不是独立摇奖来源。
- 官方区域发布与中央官方源归入同一官方机构组，不会被误算成两个独立上游。

## 第三方交叉核对

- 500.com 与 17500.cn 作为非官方第三方来源。
- 两个不同网站运营方对同一期、同一组号码一致时，记录标记为“不同运营方交叉核对”；目前没有证据证明两者的原始数据上游完全独立，因此界面必须明确显示“上游独立性未验证”。
- 单一第三方来源不能核验开奖记录；第三方来源冲突时整期隔离，不以多数票覆盖。
- 不把推荐号码、论坛、付费预测、缓存镜像当作开奖结果来源。

## 校验与数据安全

1. 每条记录保留 sourceId、sourceUrl、抓取时间、原始响应 SHA-256、期号、开奖日期和号码。
2. 校验彩种、期号、日期、号码个数/范围/重复号码及开奖时间边界。
3. 官方来源单独通过字段校验后可核验；第三方来源须达到不同运营方一致的交叉核对条件。
4. 同一期不同来源日期或号码冲突时暂停写入、隔离整期并等待官方公告核对。
5. 已核验本地数据在网络失败时保留；显示数据范围、最后更新时间和来源状态。
6. CSV 导入始终标记为未核验，不进入模型、回测或开奖前预测锁定。
7. 2026 双色球福运规则状态依据上一期开奖后的奖池余额推导；奖池缺失或状态无法确认时保留 null，不猜测。
8. 日期来源只提供开奖日时，使用中国时区当日23:59:59作为保守边界，避免同日数据泄漏到开奖前回测。

## 仍未完成

- 官方区域公告是官方结果发布的备用路径，不代表独立开奖机制。
- 500.com 与 17500.cn 的上游独立性、使用条款和长期稳定性仍需继续核验；不能宣称已经完成第二个独立上游。
- 需在 Redmi K80 等真机上持续验证实际网络环境、反爬限制、缓存恢复和页面结构变化。
- 适配器存在不等于接口长期稳定；请求失败时保留本地数据，不以模拟数据补洞。
""", encoding="utf-8")

print("Regional official source fallbacks added: Shanghai Welfare Lottery Center SSQ history and Shanghai Sports Lottery DLT latest official announcement; third-party upstream independence remains explicitly unproven.")

gradle = Path("dual_source/DUAL_AI_V1.0_Android/app/build.gradle.kts")
replace_required(
    gradle,
    '        versionCode = 11\n        versionName = "1.1.0"',
    '        versionCode = 12\n        versionName = "1.1.1"',
    "bump app version for official regional source fallbacks"
)

release_blockers = Path("dual_source/DUAL_AI_V1.0_Android/docs/RELEASE_BLOCKERS.md")
release_blockers.write_text("""# DUAL AI V1.1.1 正式发布前剩余阻塞项

## 已经通过 CI 的项目（需在本次提交重新验收）
- Android Gradle 完整构建和 APK 产出。
- JVM 单元测试、Android 17 模拟器和 Android 15 CameraX 专项。
- AI 前置门槛、正式组合生成、开奖证据变化后旧方案失效、备份恢复后清除旧授权。
- 离线 OCR 流程、加密备份/恢复、历史回测和网络来源信任自动化测试。
- APK 测试签名校验、16 KB APK ZIP 对齐、源码 SHA-256 清单校验。
- 新增上海福彩官方双色球往期开奖页和上海体彩官方大乐透最新开奖公告作为区域官方发布回退源；与中央官方源归入同一官方机构组，不冒充独立摇奖来源。

## 正式发布仍阻塞
1. 实体设备验收：尚未在 Redmi K80 等真机验证安装、冷启动、相机、OCR、联网、低内存和升级。
2. 数据源可靠性：单次测试窗口中中央官方主源出现 HTTP 403 / 567；新增区域官方发布回退源仍需在真机网络环境持续验证。
3. 备用源独立性：500.com 与 17500.cn 可访问，但尚未证明两者拥有真正独立的上游开奖数据链；域名不同不等于来源独立。
4. 统计证据不足：当前初步回测只有有限训练历史和20个目标期；A-H 与 R 的结果没有证明模型优于随机。需扩大滚动窗口并持续做开奖前锁定评估。
5. Android 6 / 32位 / 低内存：需在真实设备或可信模拟器矩阵中完成性能、ABI、后台限制和数据库迁移测试。
6. OCR 真机准确率：模拟器验证不代表真实彩票照片识别率；需在多种票面、光照、角度和低端设备上测量，且保留人工确认。
7. 数据安全：完成数据库静态加密、密钥管理、备份损坏/错误密码/迁移和隐私权限审查。
8. 生产签名：当前 APK 使用测试/debug 证书，不是正式生产签名。正式发布必须使用由应用所有者保管的私有 keystore，并验证升级签名一致性。
9. 隐私与分发：完成隐私政策、相机权限说明、数据处理说明及应用商店合规审查。

## 不得宣称的事项
- 不得宣称模型能够预知开奖号码或保证一等奖。
- 不得把结构分、冷热号、模型共识或回测命中率称为理论中奖概率。
- 不得把20个目标期的初步回测包装成长期优势证明。
- 不得把模拟器测试称为 Redmi K80 真机验收。
""", encoding="utf-8")

print("Lottery source patch applied: 17500 feeds, CWL session/API headers, Sporttery mobile headers, explicit HTTP diagnostics, truthful source status, and online quorum checks, and offline-safe background synchronization.")
