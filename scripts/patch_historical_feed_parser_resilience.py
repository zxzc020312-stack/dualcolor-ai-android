from pathlib import Path

project = Path("dual_source/DUAL_AI_V1.0_Android")
parser = project / "app/src/main/java/com/dualai/app/data/FiveHundredBackupDataSource.kt"
text = parser.read_text(encoding="utf-8")
old = '''        val output = rows.mapNotNull { row ->
            val cells = Regex("(?is)<td[^>]*>(.*?)</td>").findAll(row).map {
                decodeEntities(Regex("(?is)<[^>]+>").replace(it.groupValues[1], "").replace("&nbsp;", " ").trim())
            }.toList()
            // Some table revisions prepend a serial-number cell; locate the 5-digit issue dynamically.
            val issueIndex = cells.indexOfFirst { it.trim().matches(Regex("\\d{5}")) }
            if (issueIndex < 0) return@mapNotNull null
            val dateIndex = cells.indexOfLast { Regex("^20\\d{2}-\\d{2}-\\d{2}").containsMatchIn(it.trim()) }
            if (dateIndex <= issueIndex) return@mapNotNull null
            val rawIssue = cells[issueIndex].trim()
            val date = Regex("^20\\d{2}-\\d{2}-\\d{2}").find(cells[dateIndex].trim())?.value
                ?: return@mapNotNull null
            val numberCount = if (game == LotteryGame.SSQ) 7 else 7
            val numberStart = issueIndex + 1
            if (numberStart + numberCount > dateIndex) return@mapNotNull null
            val numberCells = cells.subList(numberStart, numberStart + numberCount)
            val (front, back) = when (game) {
                LotteryGame.SSQ -> numberCells.take(6).map(::number) to listOf(number(numberCells[6]))
                LotteryGame.DLT -> numberCells.take(5).map(::number) to numberCells.drop(5).take(2).map(::number)
            }
            val validation = com.dualai.app.domain.engine.DrawValidation.validate(game, front, back)
            require(validation.isEmpty()) { "500.com期号${rawIssue}号码校验失败：${validation.joinToString("、")}" }
            val normalizedIssue = "20$rawIssue"
            val canonicalRow = cells.joinToString("|")
            DrawEntity(
                game = game.name, issue = normalizedIssue, drawDate = date,
                frontNumbers = front.sorted().joinToString(",") { it.toString().padStart(2, '0') },
                backNumbers = back.sorted().joinToString(",") { it.toString().padStart(2, '0') },
                source = "500.com", sourceUrl = sourceUrl, verified = false,
                rawPayloadHash = sha256(canonicalRow), importedAt = importedAt,
                drawDateBoundaryEpochMillis = dateBoundary(date), confirmedBy = ""
            )
        }'''
new = '''        // A single malformed historical row must not discard an otherwise usable history page.
        // Every row is still strictly validated; malformed rows are skipped, never guessed.
        val output = rows.mapNotNull { row ->
            runCatching { parseRowStrict(row, game, sourceUrl, importedAt) }.getOrNull()
        }'''
if old not in text:
    raise SystemExit("FiveHundredHtmlParser row-loop anchor not found")
text = text.replace(old, new, 1)
insert = '''    private fun parseRowStrict(row: String, game: LotteryGame, sourceUrl: String, importedAt: Long): DrawEntity? {
        val cells = Regex("(?is)<td[^>]*>(.*?)</td>").findAll(row).map {
            decodeEntities(Regex("(?is)<[^>]+>").replace(it.groupValues[1], "").replace("&nbsp;", " ").trim())
        }.toList()
        // Some table revisions prepend a serial-number cell; locate the 5-digit issue dynamically.
        val issueIndex = cells.indexOfFirst { it.trim().matches(Regex("\\d{5}")) }
        if (issueIndex < 0) return null
        val dateIndex = cells.indexOfLast { Regex("^20\\d{2}-\\d{2}-\\d{2}").containsMatchIn(it.trim()) }
        if (dateIndex <= issueIndex) return null
        val rawIssue = cells[issueIndex].trim()
        val date = Regex("^20\\d{2}-\\d{2}-\\d{2}").find(cells[dateIndex].trim())?.value ?: return null
        val numberCount = 7
        val numberStart = issueIndex + 1
        if (numberStart + numberCount > dateIndex) return null
        val numberCells = cells.subList(numberStart, numberStart + numberCount)
        val (front, back) = when (game) {
            LotteryGame.SSQ -> numberCells.take(6).map(::number) to listOf(number(numberCells[6]))
            LotteryGame.DLT -> numberCells.take(5).map(::number) to numberCells.drop(5).take(2).map(::number)
        }
        val validation = com.dualai.app.domain.engine.DrawValidation.validate(game, front, back)
        require(validation.isEmpty()) { "500.com期号${rawIssue}号码校验失败：${validation.joinToString("、")}" }
        val normalizedIssue = "20$rawIssue"
        val canonicalRow = cells.joinToString("|")
        return DrawEntity(
            game = game.name, issue = normalizedIssue, drawDate = date,
            frontNumbers = front.sorted().joinToString(",") { it.toString().padStart(2, '0') },
            backNumbers = back.sorted().joinToString(",") { it.toString().padStart(2, '0') },
            source = "500.com", sourceUrl = sourceUrl, verified = false,
            rawPayloadHash = sha256(canonicalRow), importedAt = importedAt,
            drawDateBoundaryEpochMillis = dateBoundary(date), confirmedBy = ""
        )
    }

'''
anchor = "    private fun number(text: String): Int {"
if "private fun parseRowStrict(" not in text:
    if anchor not in text:
        raise SystemExit("FiveHundredHtmlParser helper anchor not found")
    text = text.replace(anchor, insert + anchor, 1)
parser.write_text(text, encoding="utf-8")

tests = project / "app/src/test/java/com/dualai/app/data/FiveHundredHtmlParserTest.kt"
text = tests.read_text(encoding="utf-8")
if "skipsMalformedRowWithoutDiscardingValidHistory" not in text:
    marker = "    @Test fun rejectsMalformedRowsInsteadOfGuessing() {"
    addition = '''    @Test fun skipsMalformedRowWithoutDiscardingValidHistory() {
        val html = """<table><tbody id="tdata">
            <tr><td>26001</td><td>01</td><td>03</td><td>05</td><td>07</td><td>09</td><td>11</td><td>13</td><td>2026-01-04</td></tr>
            <tr><td>26002</td><td>01</td><td>01</td><td>13</td><td>22</td><td>31</td><td>03</td><td>09</td><td>2026-01-05</td></tr>
        </tbody></table>"""
        val rows = FiveHundredHtmlParser.parse(html, LotteryGame.DLT, "https://datachart.500.com/dlt")
        assertEquals(1, rows.size)
        assertEquals("2026001", rows.single().issue)
    }

'''
    if marker not in text:
        raise SystemExit("FiveHundredHtmlParserTest insertion anchor not found")
    tests.write_text(text.replace(marker, addition + marker, 1), encoding="utf-8")

deviceTest = project / "app/src/androidTest/java/com/dualai/app/DeviceTest.kt"
text = deviceTest.read_text(encoding="utf-8")
old = '''                val draws = sync.reconciliation.accepted
                check(draws.size >= 100) { "已核验历史不足100期，无法运行滚动回测：${game.name} ${draws.size}" }'''
new = '''                val draws = sync.reconciliation.accepted
                val statusCounts = sync.reconciliation.decisions.groupingBy { it.status }.eachCount()
                val sourceSummary = sync.sourceHealth.joinToString { "${it.sourceId}=${if (it.reachable) "ok" else it.lastError?.take(90)}" }
                val sample = sync.reconciliation.decisions.take(5).joinToString { "${it.issue}:${it.status}:${it.detail}" }
                val inputSummary = "game=${game.name} fetched=${sync.fetchedCount} accepted=${draws.size} statuses=$statusCounts sources=$sourceSummary sample=$sample"
                android.util.Log.i("DualBacktest", "BACKTEST_INPUT $inputSummary")
                check(draws.size >= 100) { "已核验历史不足100期，无法运行滚动回测：${draws.size}；$inputSummary" }'''
if old not in text:
    raise SystemExit("Rolling backtest diagnostics anchor not found")
deviceTest.write_text(text.replace(old, new, 1), encoding="utf-8")

print("500.com parser now skips individually malformed rows while keeping strict validation; added a regression test and detailed backtest source diagnostics.")
