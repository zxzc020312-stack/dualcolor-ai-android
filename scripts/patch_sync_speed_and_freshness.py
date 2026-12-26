from pathlib import Path
import math

PROJECT = Path("dual_source/DUAL_AI_V1.0_Android")
MAIN = PROJECT / "app/src/main/java/com/dualai/app"
TEST = PROJECT / "app/src/test/java/com/dualai/app/data"

def replace(path: Path, old: str, new: str, label: str) -> None:
    source = path.read_text(encoding="utf-8")
    if new in source:
        return
    if old not in source:
        raise SystemExit(label + ": source anchor missing in " + str(path))
    path.write_text(source.replace(old, new, 1), encoding="utf-8")

# Shared incremental policy: 20 recent draws for a normal refresh, widen only
# when a real period gap is detected, and reserve 5000 for explicit full-history repair.
policy = MAIN / "data/IncrementalFetchPolicy.kt"
policy.write_text(r'''package com.dualai.app.data

import kotlin.math.ceil

object IncrementalFetchPolicy {
    const val FAST_REFRESH_LIMIT = 20
    const val GAP_REPAIR_LIMIT = 500
    const val FULL_HISTORY_LIMIT = 5000

    fun manualLimit(fullHistory: Boolean, hasGap: Boolean): Int = when {
        fullHistory -> FULL_HISTORY_LIMIT
        hasGap -> GAP_REPAIR_LIMIT
        else -> FAST_REFRESH_LIMIT
    }

    fun backupYearsBack(limit: Int): Int {
        require(limit in 1..5000)
        return (ceil(limit / 150.0).toInt() - 1).coerceAtLeast(0)
    }
}
''', encoding="utf-8")

# Data-source health must report returned issue and row count, not just HTTP reachability.
replace(
    MAIN / "data/DrawDataSource.kt",
    '''data class DataSourceHealth(
    val sourceId: String,
    val reachable: Boolean,
    val lastSuccessAt: Long?,
    val lastError: String?
)
''',
    '''data class DataSourceHealth(
    val sourceId: String,
    val reachable: Boolean,
    val lastSuccessAt: Long?,
    val lastError: String?,
    val latestIssue: String? = null,
    val rowCount: Int = 0
)
''',
    "source health metadata"
)

# Keep parallel fetching; attach the newest parsed issue to each source health row.
replace(
    MAIN / "data/DrawReconciliation.kt",
    'health += DataSourceHealth(source.sourceId, true, fetchedAt, null)',
    'health += DataSourceHealth(source.sourceId, true, fetchedAt, null, rows.maxByOrNull { it.issue.toLongOrNull() ?: 0L }?.issue, rows.size)',
    "source latest issue reporting"
)

# Avoid querying several years of 500.com history for a normal 20-draw refresh.
replace(
    MAIN / "data/FiveHundredBackupDataSource.kt",
    'val yearsBack = kotlin.math.ceil(limit / 150.0).toInt() + 1',
    'val yearsBack = IncrementalFetchPolicy.backupYearsBack(limit)',
    "500.com incremental window"
)
replace(
    MAIN / "data/FiveHundredBackupDataSource.kt",
    'connectTimeout = 15_000; readTimeout = 25_000',
    'connectTimeout = 8_000; readTimeout = 12_000',
    "500.com bounded timeout"
)

# The 17500 feed is a secondary mirror; bound its blocking wait so a slow backup
# cannot hold the whole parallel refresh for 25 seconds.
replace(
    MAIN / "data/OfficialLotteryDataSources.kt",
    'conn.connectTimeout=12000\n        conn.readTimeout=25000',
    'conn.connectTimeout=8000\n        conn.readTimeout=12000',
    "17500 bounded timeout"
)

# Home refresh uses incremental 20-draw requests unless a gap or full-history
# request explicitly requires a wider repair.
home = MAIN / "ui/screens/HomeScreen.kt"
hs = home.read_text(encoding="utf-8")
hs = hs.replace(
    'syncRepository.sync(game, if(fullHistory) 5000 else if (gaps.isEmpty()) 200 else 500)',
    'syncRepository.sync(game, IncrementalFetchPolicy.manualLimit(fullHistory, gaps.isNotEmpty()))'
)
hs = hs.replace('手动更新最近200期', '手动快速更新最近20期')
hs = hs.replace('更新时自动查找同年期号间的缺口，最多向前核对 5000 期。',
                '普通更新只拉取最近20期；发现期号缺口自动扩大核验范围；需要时可手动查询全部历史（最多5000期）。')
hs = hs.replace(
    'val sourceStatus = summary.networkReport.sourceHealth.joinToString("；") { "${it.sourceId}:${if (it.reachable) "可用" else "失败"}" }',
    'val sourceStatus = summary.networkReport.sourceHealth.joinToString("；") { "${it.sourceId}:${if (it.reachable) "可用" else "失败"}" + (it.latestIssue?.let { issue -> " 最新" + issue + "（" + it.rowCount + "条）" } ?: "") }'
)
home.write_text(hs, encoding="utf-8")

# Background refresh follows the same incremental policy; DrawSyncRepository
# still expands the range automatically when it detects a real issue gap.
replace(
    MAIN / "data/DrawSyncWorker.kt",
    'sync(game, 200)',
    'sync(game, IncrementalFetchPolicy.FAST_REFRESH_LIMIT)',
    "background incremental refresh"
)

# Persist clear freshness diagnostics: distinguish an accessible source from
# a source whose latest issue has actually advanced into the local database.
repo_file = MAIN / "data/local/DrawSyncRepository.kt"
rs = repo_file.read_text(encoding="utf-8")
rs = rs.replace(
    '        val attemptedAt = nowEpochMillis()\n        val drawDao = database.drawDao()',
    '        val attemptedAt = nowEpochMillis()\n        val drawDao = database.drawDao()\n        val beforeLatestIssue = drawDao.latest(game.name, 1).firstOrNull()?.issue'
)
old_summary = '''        val sourceSummary = report.sourceHealth.joinToString("; ") { health ->
            "${health.sourceId}:${if (health.reachable) "OK" else "FAIL"}${health.lastError?.let { "($it)" } ?: ""}"
        }
        val statusMessage = buildString {
            append(when { !successful -> "未获得可用数据，保留历史记录"; primaryAccepted -> "官方来源核验更新成功"; else -> "主源未采纳，采用双备用源一致的结果" })
'''
new_summary = '''        val afterLatestIssue = drawDao.latest(game.name, 1).firstOrNull()?.issue
        val officialIds = if (game == LotteryGame.SSQ) setOf("cwl.gov.cn", "swlc.net.cn")
            else setOf("sporttery.cn", "shsportslottery.com")
        val officialLatestIssue = report.sourceHealth.filter { it.sourceId in officialIds }
            .mapNotNull { it.latestIssue }.maxByOrNull { it.toLongOrNull() ?: 0L }
        val latestAdvanced = afterLatestIssue != null &&
            (beforeLatestIssue == null || (afterLatestIssue.toLongOrNull() ?: 0L) > (beforeLatestIssue.toLongOrNull() ?: 0L))
        val sourceSummary = report.sourceHealth.joinToString("; ") { health ->
            "${health.sourceId}:${if (health.reachable) "OK" else "FAIL"}" +
                (health.latestIssue?.let { " 最新" + it + "/" + health.rowCount + "条" } ?: "") +
                (health.lastError?.let { "($it)" } ?: "")
        }
        val statusMessage = buildString {
            append(when {
                !successful -> "未获得可用数据，保留历史记录"
                primaryAccepted && latestAdvanced -> "官方来源核验成功，最新期号从${beforeLatestIssue ?: "无"}推进到${afterLatestIssue}"
                primaryAccepted && officialLatestIssue != null && afterLatestIssue != null &&
                    (officialLatestIssue.toLongOrNull() ?: 0L) > (afterLatestIssue.toLongOrNull() ?: 0L) ->
                    "官方源已返回更高期号${officialLatestIssue}，但本地最新仍为${afterLatestIssue}；请查看冲突/无效记录"
                primaryAccepted -> "官方来源核验完成，本地最新期号${afterLatestIssue ?: "未知"}；本次未发现更新期"
                else -> "主源未采纳，采用双备用源一致的结果"
            })
'''
if old_summary not in rs:
    raise SystemExit("sync status summary anchor missing")
rs = rs.replace(old_summary, new_summary, 1)
repo_file.write_text(rs, encoding="utf-8")

# Focused unit tests for the incremental fetch window.
TEST.mkdir(parents=True, exist_ok=True)
test = TEST / "IncrementalFetchPolicyTest.kt"
test.write_text(r'''package com.dualai.app.data

import org.junit.Assert.assertEquals
import org.junit.Test

class IncrementalFetchPolicyTest {
    @Test fun manualRefreshDefaultsToTwentyRecentDraws() {
        assertEquals(20, IncrementalFetchPolicy.manualLimit(fullHistory = false, hasGap = false))
    }

    @Test fun actualGapWidensTheRefreshAndFullHistoryRemainsExplicit() {
        assertEquals(500, IncrementalFetchPolicy.manualLimit(fullHistory = false, hasGap = true))
        assertEquals(5000, IncrementalFetchPolicy.manualLimit(fullHistory = true, hasGap = false))
    }

    @Test fun backupWindowDoesNotFetchMultipleYearsForRecentRefresh() {
        assertEquals(0, IncrementalFetchPolicy.backupYearsBack(20))
        assertEquals(1, IncrementalFetchPolicy.backupYearsBack(200))
        assertEquals(3, IncrementalFetchPolicy.backupYearsBack(500))
    }
}
''', encoding="utf-8")

print("INCREMENTAL_SYNC_AND_LATEST_ISSUE_DIAGNOSTICS_OK")
