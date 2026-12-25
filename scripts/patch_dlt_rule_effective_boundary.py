from pathlib import Path

def edit(rel, replacements):
    path = Path("dual_source/DUAL_AI_V1.0_Android") / rel
    source = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if old in source:
            source = source.replace(old, new, 1)
        elif new not in source:
            raise SystemExit("Anchor missing in " + rel + ": " + old[:100])
    path.write_text(source, encoding="utf-8")

edit("app/src/main/java/com/dualai/app/domain/rules/OfficialRules.kt", [
    ('object OfficialRules {\n', '''object OfficialRules {
    const val DLT_2026_EFFECTIVE_ISSUE = "2026014"
    const val DLT_2026_EFFECTIVE_DRAW_DATE = "2026-02-02"

    /** The 2026 DLT rules start with issue 26014; require the matching draw date too. */
    fun isDlt2026Draw(issue: String, drawDate: String): Boolean =
        issue >= DLT_2026_EFFECTIVE_ISSUE && drawDate.take(10) >= DLT_2026_EFFECTIVE_DRAW_DATE

'''),
    ('note = "七个奖级按前区、后区命中数判定；奖金金额受奖池及规则条款影响。"',
     'note = "第26014期（2026-02-02开奖）起执行七个奖级规则；奖金金额受奖池及规则条款影响。"')
])

edit("app/src/main/java/com/dualai/app/domain/engine/TicketPrizeChecker.kt", [
    ('import com.dualai.app.domain.rules.AwardTier\n', 'import com.dualai.app.domain.rules.AwardTier\nimport com.dualai.app.domain.rules.OfficialRules\n'),
    ('    private const val DLT_NEW_RULE_DATE = "2026-01-31"\n', ''),
    ('LotteryGame.DLT -> checkDlt(frontHits, backHits, draw.drawDate)',
     'LotteryGame.DLT -> checkDlt(frontHits, backHits, draw.issue, draw.drawDate)'),
    ('private fun checkDlt(frontHits: Int, backHits: Int, drawDate: String): TicketPrizeCheck {\n        if (drawDate < DLT_NEW_RULE_DATE) {',
     'private fun checkDlt(frontHits: Int, backHits: Int, issue: String, drawDate: String): TicketPrizeCheck {\n        if (!OfficialRules.isDlt2026Draw(issue, drawDate)) {')
])

edit("app/src/main/java/com/dualai/app/domain/engine/TicketPrizeChecker.kt", [
    ('''if (!OfficialRules.isDlt2026Draw(issue, drawDate)) {
            return TicketPrizeCheck(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, null, frontHits, backHits, "该期未同时达到第26014期及2026-02-02开奖日期的新规边界，暂不自动判奖，避免误判。")
        }''',
     '''if (!OfficialRules.isDlt2026Draw(issue, drawDate)) {
            val legacyTopTier = when {
                frontHits == 5 && backHits == 2 -> AwardTier.FIRST
                frontHits == 5 && backHits == 1 -> AwardTier.SECOND
                else -> null
            }
            return if (legacyTopTier != null) {
                TicketPrizeCheck(TicketPrizeStatus.AWARDED, legacyTopTier, frontHits, backHits,
                    "旧规则期的一、二等奖命中条件与现行规则一致。")
            } else {
                TicketPrizeCheck(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, null, frontHits, backHits,
                    "该期属于第26014期之前的大乐透旧规则；当前仅自动核对一、二等奖，其他奖级暂不判定。")
            }
        }''')
])

edit("app/src/main/java/com/dualai/app/domain/engine/RollingBacktestEngine.kt", [
    ('import com.dualai.app.domain.model.LotteryGame\n', 'import com.dualai.app.domain.model.LotteryGame\nimport com.dualai.app.domain.rules.OfficialRules\n'),
    ('LotteryGame.DLT -> draw.drawDate >= "2026-01-31"',
     'LotteryGame.DLT -> OfficialRules.isDlt2026Draw(draw.issue, draw.drawDate)')
])

edit("app/src/test/java/com/dualai/app/domain/engine/TicketPrizeCheckerTest.kt", [
    ('draw(LotteryGame.DLT, "2026014", "2026-01-31", listOf(1,2,3,4,5), listOf(6,7))',
     'draw(LotteryGame.DLT, "2026014", "2026-02-02", listOf(1,2,3,4,5), listOf(6,7))'),
    ('draw(LotteryGame.DLT, "2026013", "2026-01-28", listOf(1,2,3,4,5), listOf(6,7))',
     'draw(LotteryGame.DLT, "2026013", "2026-01-31", listOf(1,2,3,4,5), listOf(6,7))')
])
test_path = Path("dual_source/DUAL_AI_V1.0_Android/app/src/test/java/com/dualai/app/domain/engine/TicketPrizeCheckerTest.kt")
test_source = test_path.read_text(encoding="utf-8")
anchor = '''        assertEquals(AwardTier.FIRST, first.tier)
        assertEquals(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, legacy.status)
'''
addition = '''        assertEquals(AwardTier.FIRST, first.tier)
        assertEquals(TicketPrizeStatus.AWARDED, legacy.status)
        assertEquals(AwardTier.FIRST, legacy.tier)
        val legacySecond = TicketPrizeChecker.check(ticket, draw(LotteryGame.DLT, "2026013", "2026-01-31", listOf(1,2,3,4,5), listOf(6,8)))
        val legacyLower = TicketPrizeChecker.check(ticket, draw(LotteryGame.DLT, "2026013", "2026-01-31", listOf(1,2,3,4,5), listOf(8,9)))
        assertEquals(TicketPrizeStatus.AWARDED, legacySecond.status)
        assertEquals(AwardTier.SECOND, legacySecond.tier)
        assertEquals(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, legacyLower.status)
        val issueTooEarly = TicketPrizeChecker.check(ticket, draw(LotteryGame.DLT, "2026013", "2026-02-02", listOf(1,2,3,4,5), listOf(8,9)))
        val dateTooEarly = TicketPrizeChecker.check(ticket, draw(LotteryGame.DLT, "2026014", "2026-01-31", listOf(1,2,3,4,5), listOf(8,9)))
        assertEquals(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, issueTooEarly.status)
        assertEquals(TicketPrizeStatus.LEGACY_RULE_UNSUPPORTED, dateTooEarly.status)
'''
if anchor in test_source:
    test_source = test_source.replace(anchor, addition, 1)
elif addition not in test_source:
    raise SystemExit("DLT rule boundary test anchor missing")
test_path.write_text(test_source, encoding="utf-8")
print("DLT_ISSUE_AND_DRAW_DATE_RULE_BOUNDARY_PATCH_OK")
