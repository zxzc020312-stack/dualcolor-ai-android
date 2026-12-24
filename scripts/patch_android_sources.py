from pathlib import Path

root = Path("dual_source/DUAL_AI_V1.0_Android/app/src/main/java/com/dualai/app")

# Kotlin interprets "$value注" as a reference to a variable named value注.
models = root / "ui/screens/ModelsScreen.kt"
model_text = models.read_text(encoding="utf-8")
model_text = model_text.replace("$value注", "${value}注")
models.write_text(model_text, encoding="utf-8")

# The records UI already calls these Room DAO methods; add their implementations.
daos = root / "data/local/Daos.kt"
dao_text = daos.read_text(encoding="utf-8")
required = [
    "existingCanonicalKeys(game: String, keys: List<String>)",
    "spentForIssue(game: String, issue: String)",
    "spentBetween(start: Long, end: Long)",
    "suspend fun insertAll(rows: List<TicketEntity>)",
    "suspend fun deleteById(id: Long)",
]
if not all(signature in dao_text for signature in required):
    anchor = "    @Insert(onConflict = OnConflictStrategy.IGNORE)\n    suspend fun insert(ticket: TicketEntity): Long\n"
    if anchor not in dao_text:
        raise SystemExit("TicketDao insertion anchor not found; source layout changed")
    additions = '''

    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun insertAll(rows: List<TicketEntity>): List<Long>

    @Query("SELECT canonicalKey FROM tickets WHERE game = :game AND canonicalKey IN (:keys)")
    suspend fun existingCanonicalKeys(game: String, keys: List<String>): List<String>

    @Query("SELECT COALESCE(SUM(amountFen), 0) FROM tickets WHERE game = :game AND issue = :issue")
    suspend fun spentForIssue(game: String, issue: String): Long

    @Query("SELECT COALESCE(SUM(amountFen), 0) FROM tickets WHERE createdAt >= :start AND createdAt <= :end")
    suspend fun spentBetween(start: Long, end: Long): Long

    @Query("DELETE FROM tickets WHERE id = :id")
    suspend fun deleteById(id: Long): Int
'''
    dao_text = dao_text.replace(anchor, anchor + additions, 1)
    if not all(signature in dao_text for signature in required):
        raise SystemExit("TicketDao compile-fix verification failed")
    daos.write_text(dao_text, encoding="utf-8")

print("DUAL AI Kotlin CI source fixes applied and verified.")
