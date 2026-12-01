import tempfile
import unittest
from pathlib import Path

from agno.db.schemas.memory import UserMemory
from agno.db.sqlite import SqliteDb


class AgnoMemoryPersistenceTests(unittest.TestCase):
    def test_user_memory_is_retrievable_across_db_instances(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_file = str(Path(temp_dir) / "memory-test.db")
            writer = SqliteDb(db_file=db_file)
            reader = SqliteDb(db_file=db_file)
            try:
                saved = writer.upsert_user_memory(
                    UserMemory(
                        user_id="staff_bahia",
                        memory="Usar dados do Brasileirão 2024 com escopo explícito.",
                        topics=["scouting"],
                    )
                )
                memories = reader.get_user_memories(user_id="staff_bahia")
            finally:
                writer.db_engine.dispose()
                reader.db_engine.dispose()

        self.assertIsNotNone(saved)
        self.assertEqual(len(memories), 1)
        self.assertIn("Brasileirão 2024", memories[0].memory)


if __name__ == "__main__":
    unittest.main()
