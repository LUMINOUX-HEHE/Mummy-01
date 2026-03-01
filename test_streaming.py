"""Test streaming file extraction pipeline."""
import sys
import os
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, '.')

from mummy.core.streaming_file_extractor import StreamingFileExtractor


def test_streaming_extraction():
    """Test that StreamingFileExtractor correctly extracts files from streamed chunks."""
    tmpdir = tempfile.mkdtemp(prefix='stream_test_')
    print(f"Test dir: {tmpdir}")

    # Simulate a streaming AI response with two files
    chunks = [
        "Here is the implementation:\n\n",
        "```python\n# File: ",
        "backend/models/user.py\n",
        "class User:\n",
        "    def __init__(self, name):\n",
        "        self.name = name\n",
        "```\n\n",
        "And now the service:\n\n",
        "```typescript\n",
        "// File: backend/services/auth.ts\n",
        "export class AuthService {\n",
        "  login(user: string) {\n",
        "    return true;\n  }\n",
        "}\n```\n",
        "\nDone!",
    ]

    extractor = StreamingFileExtractor(
        project_root=tmpdir,
        tracker=None,
        frontend_subdir="",
        is_frontend_phase=False,
        phase_name="test",
    )

    for chunk in chunks:
        extractor.feed(chunk)

    content = extractor.finalize()

    print(f"Files extracted: {extractor.files_count}")
    print(f"Materialized: {extractor.materialized_files}")
    print(f"Total content length: {len(content)}")
    print(f"Elapsed: {extractor.elapsed:.2f}s")

    # Verify files exist on disk
    for fpath in extractor.materialized_files:
        full = Path(tmpdir) / fpath
        exists = full.exists()
        size = len(full.read_text()) if exists else 0
        print(f"  {fpath}: exists={exists} ({size} bytes)")

    # Cleanup
    shutil.rmtree(tmpdir)

    assert extractor.files_count == 2, f"Expected 2 files, got {extractor.files_count}"
    print("\nSTREAMING EXTRACTION TEST PASSED!")


def test_frontend_prefix():
    """Test that frontend files get proper prefix."""
    tmpdir = tempfile.mkdtemp(prefix='stream_test_')

    chunks = [
        "```tsx\n// File: src/App.tsx\n",
        "export default function App() {\n",
        "  return <div>Hello</div>;\n",
        "}\n```\n",
    ]

    extractor = StreamingFileExtractor(
        project_root=tmpdir,
        tracker=None,
        frontend_subdir="frontend",
        is_frontend_phase=True,
        phase_name="test_frontend",
    )

    for chunk in chunks:
        extractor.feed(chunk)
    extractor.finalize()

    print(f"\nFrontend files: {extractor.materialized_files}")
    assert extractor.files_count == 1, f"Expected 1 file, got {extractor.files_count}"

    # Check that it has the frontend prefix
    fpath = extractor.materialized_files[0]
    assert "frontend/" in fpath, f"Expected frontend/ prefix, got: {fpath}"

    shutil.rmtree(tmpdir)
    print("FRONTEND PREFIX TEST PASSED!")


def test_markdown_header_pattern():
    """Test markdown ### File: header pattern."""
    tmpdir = tempfile.mkdtemp(prefix='stream_test_')

    chunks = [
        "### File: backend/routes/api.py\n",
        "```python\n",
        "from flask import Blueprint\n",
        "api = Blueprint('api', __name__)\n",
        "```\n",
    ]

    extractor = StreamingFileExtractor(
        project_root=tmpdir,
        tracker=None,
        frontend_subdir="",
        is_frontend_phase=False,
        phase_name="test_md",
    )

    for chunk in chunks:
        extractor.feed(chunk)
    extractor.finalize()

    print(f"\nMarkdown header files: {extractor.materialized_files}")
    assert extractor.files_count == 1, f"Expected 1 file, got {extractor.files_count}"

    shutil.rmtree(tmpdir)
    print("MARKDOWN HEADER PATTERN TEST PASSED!")


if __name__ == "__main__":
    test_streaming_extraction()
    test_frontend_prefix()
    test_markdown_header_pattern()
    print("\n=== ALL STREAMING TESTS PASSED ===")
