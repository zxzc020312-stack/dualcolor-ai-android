package com.dualai.app.domain.engine

import com.dualai.app.domain.model.LotteryGame
import com.dualai.app.domain.model.Ticket
import java.net.URLDecoder
import java.net.URLEncoder

/** A durable, versioned snapshot of the custom builder, independent from purchase and forecast locks. */
data class CustomPlanDraft(
    val game: LotteryGame,
    val count: String,
    val budget: String,
    val budgetPeriod: String,
    val optimize: Boolean,
    val fields: List<String>,
    val rows: List<Ticket>,
    val pinnedKeys: Set<String>,
    val plan: PlanOptions,
    val stale: Boolean,
    val showAdvanced: Boolean,
    val details: String,
    val sourceFingerprint: String,
    val old: TopReport?,
    val baseline: TopReport?
)

/**
 * Serializes the user's in-progress custom plan into the existing saved_plans table.
 * This is deliberately separate from TicketPayloadCodec: draft rows must retain display order,
 * and an empty draft (before generation) is valid.
 */
object CustomPlanDraftCodec {
    private const val MAGIC = "DUAL_CUSTOM_PLAN_DRAFT_V1"
    private const val END = "END_CUSTOM_PLAN_DRAFT"
    private const val FIELD_COUNT = 11

    fun slot(game: LotteryGame): String = "CUSTOM_DRAFT_" + game.name

    fun encode(draft: CustomPlanDraft): String {
        validate(draft)
        val out = mutableListOf<String>()
        fun put(value: String) { out += encodeText(value) }
        fun putSet(values: Set<Int>) {
            put(values.size.toString())
            values.sorted().forEach { put(it.toString()) }
        }
        fun putMap(values: Map<Int, Int>) {
            put(values.size.toString())
            values.toSortedMap().forEach { (key, value) -> put(key.toString()); put(value.toString()) }
        }
        fun putReport(report: TopReport?) {
            put(if (report == null) "0" else "1")
            if (report != null) {
                put(report.first.toString()); put(report.second.toString()); put(report.union.toString())
                put(report.total.toString()); put(report.increments.size.toString())
                report.increments.forEach { put(it.toString()) }
            }
        }

        put(MAGIC)
        put(draft.game.name)
        put(draft.count)
        put(draft.budget)
        put(draft.budgetPeriod)
        put(draft.optimize.toString())
        put(draft.stale.toString())
        put(draft.showAdvanced.toString())
        put(draft.details)
        put(draft.sourceFingerprint)
        put(draft.fields.size.toString())
        draft.fields.forEach(::put)
        put(encodeTicketsPreservingOrder(draft.rows))
        put(draft.pinnedKeys.size.toString())
        draft.pinnedKeys.sorted().forEach(::put)

        val c = draft.plan.c
        putSet(c.fixedFront); putSet(c.excludedFront); putSet(c.fixedBack); putSet(c.excludedBack)
        putMap(draft.plan.frontMin); putMap(draft.plan.backMin)
        put(draft.plan.pairMax.toString())
        put(draft.plan.consecutiveMax.toString())
        putSet(draft.plan.previous)
        put(draft.plan.repeatMax.toString())
        put(draft.plan.optimize.toString())
        putReport(draft.old)
        putReport(draft.baseline)
        put(END)
        return out.joinToString("\n")
    }

    fun decode(payload: String): CustomPlanDraft {
        require(payload.isNotBlank()) { "自定义方案草稿为空" }
        val tokens = payload.split('\n')
        var index = 0
        fun next(): String {
            require(index < tokens.size) { "自定义方案草稿不完整" }
            return decodeText(tokens[index++])
        }
        fun nextInt(min: Int = 0, max: Int = Int.MAX_VALUE): Int {
            val value = next().toIntOrNull() ?: error("自定义方案草稿数字字段损坏")
            require(value in min..max) { "自定义方案草稿数字字段超出范围" }
            return value
        }
        fun nextLong(min: Long = 1, max: Long = Long.MAX_VALUE): Long {
            val value = next().toLongOrNull() ?: error("自定义方案草稿数值字段损坏")
            require(value in min..max) { "自定义方案草稿数值字段超出范围" }
            return value
        }
        fun nextBoolean(): Boolean = when (val value = next()) {
            "true" -> true
            "false" -> false
            else -> error("自定义方案草稿布尔字段损坏：" + value)
        }
        fun nextSet(max: Int): Set<Int> {
            val size = nextInt(0, max)
            return List(size) { nextInt(1, max) }.toSet().also { require(it.size == size) { "自定义方案草稿号码重复" } }
        }
        fun nextMap(max: Int): Map<Int, Int> {
            val size = nextInt(0, max)
            val result = linkedMapOf<Int, Int>()
            repeat(size) {
                val key = nextInt(1, max)
                val value = nextInt(1, 30)
                require(result.put(key, value) == null) { "自定义方案草稿次数设置重复" }
            }
            return result
        }
        fun nextReport(): TopReport? {
            return when (next()) {
                "0" -> null
                "1" -> {
                    val first = nextInt()
                    val second = nextInt()
                    val union = nextInt()
                    val total = nextLong()
                    val n = nextInt(0, 30)
                    val increments = List(n) { nextInt() }
                    require(first <= total && second <= total && union <= total && increments.all { it <= total })
                    TopReport(first, second, union, increments, total)
                }
                else -> error("自定义方案草稿覆盖报告标记损坏")
            }
        }

        require(next() == MAGIC) { "不支持的自定义方案草稿版本" }
        val game = LotteryGame.valueOf(next())
        val count = next()
        val budget = next()
        val budgetPeriod = next()
        val optimize = nextBoolean()
        val stale = nextBoolean()
        val showAdvanced = nextBoolean()
        val details = next()
        val sourceFingerprint = next()
        val fieldCount = nextInt(0, FIELD_COUNT)
        require(fieldCount == FIELD_COUNT) { "自定义条件字段数量不匹配" }
        val fields = List(fieldCount) { next() }
        val rows = decodeTickets(next())
        val pinnedCount = nextInt(0, 30)
        val pinnedKeys = List(pinnedCount) { next() }.toSet()
        require(pinnedKeys.size == pinnedCount) { "自定义方案锁定注重复" }

        val constraints = NumberConstraints(
            fixedFront = nextSet(game.frontPoolSize),
            excludedFront = nextSet(game.frontPoolSize),
            fixedBack = nextSet(game.backPoolSize),
            excludedBack = nextSet(game.backPoolSize)
        )
        val frontMin = nextMap(game.frontPoolSize)
        val backMin = nextMap(game.backPoolSize)
        val pairMax = nextInt(0, 7)
        val consecutiveMax = nextInt(0, game.frontPickCount - 1)
        val previous = nextSet(game.frontPoolSize)
        val repeatMax = nextInt(0, game.frontPickCount)
        val planOptimize = nextBoolean()
        val old = nextReport()
        val baseline = nextReport()
        require(next() == END && index == tokens.size) { "自定义方案草稿尾部损坏" }

        return CustomPlanDraft(
            game, count, budget, budgetPeriod, optimize, fields, rows, pinnedKeys,
            PlanOptions(constraints, frontMin, backMin, pairMax, consecutiveMax, previous, repeatMax, planOptimize),
            stale, showAdvanced, details, sourceFingerprint, old, baseline
        ).also(::validate)
    }

    private fun validate(draft: CustomPlanDraft) {
        val game = draft.game
        require(draft.fields.size == FIELD_COUNT) { "自定义条件必须包含 " + FIELD_COUNT + " 项" }
        require(draft.rows.size <= 30 && draft.rows.all { it.game == game }) { "自定义方案彩种或注数不匹配" }
        require(draft.rows.map { it.canonicalKey }.distinct().size == draft.rows.size) { "自定义方案存在重复组合" }
        require(draft.pinnedKeys.all { key -> draft.rows.any { it.canonicalKey == key } }) { "锁定注不属于当前方案" }
        val c = draft.plan.c
        require(c.fixedFront.intersect(c.excludedFront).isEmpty() && c.fixedBack.intersect(c.excludedBack).isEmpty()) { "固定号码与弃号冲突" }
        require(c.fixedFront.size <= game.frontPickCount && c.fixedBack.size <= game.backPickCount) { "固定号码数量超出彩种规则" }
        require((c.fixedFront + c.excludedFront + draft.plan.previous).all { it in 1..game.frontPoolSize }) { "前区约束号码超出范围" }
        require((c.fixedBack + c.excludedBack).all { it in 1..game.backPoolSize }) { "后区约束号码超出范围" }
        require(draft.plan.frontMin.all { (n, k) -> n in 1..game.frontPoolSize && k in 1..30 })
        require(draft.plan.backMin.all { (n, k) -> n in 1..game.backPoolSize && k in 1..30 })
        require(draft.plan.pairMax in 0..7 && draft.plan.consecutiveMax in 0..game.frontPickCount - 1 && draft.plan.repeatMax in 0..game.frontPickCount)
    }

    private fun encodeTicketsPreservingOrder(rows: List<Ticket>): String = rows.joinToString("\n") { ticket ->
        listOf(
            ticket.game.name,
            ticket.front.joinToString(",") { it.toString().padStart(2, '0') },
            ticket.back.joinToString(",") { it.toString().padStart(2, '0') }
        ).joinToString("|")
    }

    private fun decodeTickets(value: String): List<Ticket> =
        if (value.isBlank()) emptyList() else TicketPayloadCodec.decode(value)

    private fun encodeText(value: String): String = URLEncoder.encode(value, "UTF-8")
    private fun decodeText(value: String): String = URLDecoder.decode(value, "UTF-8")
}
