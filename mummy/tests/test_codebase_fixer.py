import sys
from pathlib import Path
from unittest.mock import MagicMock, patch


sys.path.insert(0, str(Path(__file__).parent.parent))


from mummy.core.codebase_fixer import CodebaseFixer, FastFixer


def test_fast_fixer_resolves_directory_imports_to_barrel_exports(temp_project_root):
    frontend_src = temp_project_root / 'frontend' / 'src'
    layout_dir = frontend_src / 'components' / 'layout'
    sections_dir = frontend_src / 'components' / 'sections'
    layout_dir.mkdir(parents=True)
    sections_dir.mkdir(parents=True)

    (layout_dir / 'index.ts').write_text("export { Layout } from './Layout'\n", encoding='utf-8')
    (layout_dir / 'Layout.tsx').write_text("export const Layout = () => null\n", encoding='utf-8')
    (layout_dir / 'Section.tsx').write_text("export const Section = () => null\n", encoding='utf-8')
    (sections_dir / 'Hero.tsx').write_text(
        "import { Section } from '@/components/layout'\nexport const Hero = () => <Section />\n",
        encoding='utf-8',
    )

    fixer = FastFixer(temp_project_root)
    result = fixer.try_fast_fix(
        'TS2305: Module \'"@/components/layout"\' has no exported member \'Section\'.',
        'src/components/sections/Hero.tsx',
        1,
    )

    updated_index = (layout_dir / 'index.ts').read_text(encoding='utf-8')

    assert result is not None
    assert "Section" in result
    assert "export { Section } from './Section'" in updated_index


def test_codebase_fixer_caps_parallel_nvidia_jobs_to_available_keys(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.nvidia_keys = ['key-1', 'key-2']
    config = {
        'system': {
            'max_parallel_fixer_llm_nvidia': 1,
        },
        'agents': {
            'fixer': {
                'provider': 'nvidia',
            }
        }
    }

    fixer = CodebaseFixer(temp_project_root, ai_interface=ai_interface, config=config)

    assert fixer._get_effective_parallel_llm(3) == 1
    assert fixer._get_effective_parallel_llm(1) == 1


def test_codebase_fixer_ignores_test_file_tsc_errors_when_configured(temp_project_root):
    frontend_root = temp_project_root / 'frontend'
    frontend_root.mkdir(parents=True)
    (frontend_root / 'tsconfig.json').write_text('{"compilerOptions":{"jsx":"react-jsx"}}', encoding='utf-8')

    ai_interface = MagicMock()
    fixer = CodebaseFixer(
        temp_project_root,
        ai_interface=ai_interface,
        config={'system': {'exclude_test_files_from_fixing': True}},
    )

    tsc_output = (
        "src/App.tsx(3,5): error TS2304: Cannot find name 'React'.\n"
        "src/__tests__/App.test.tsx(8,9): error TS2339: Property 'toBeInTheDocument' does not exist.\n"
    )

    with patch('mummy.core.codebase_fixer.subprocess.run') as mock_run:
        mock_run.return_value = MagicMock(stdout=tsc_output, stderr='')
        errors = fixer._run_tsc_and_parse_errors()

    assert len(errors) == 1
    assert errors[0]['file'] == 'src/App.tsx'


def test_codebase_fixer_executes_text_tool_calls(temp_project_root):
    layout_dir = temp_project_root / 'frontend' / 'src' / 'components' / 'layout'
    layout_dir.mkdir(parents=True)
    index_file = layout_dir / 'index.ts'
    index_file.write_text(
        "export { default as Footer.styles } from './Footer.styles'\n",
        encoding='utf-8',
    )

    fixer = CodebaseFixer(temp_project_root, ai_interface=MagicMock(), config={})

    results = fixer._execute_text_tool_calls(
        '[TOOL_CALLS]edit_file{"path":"frontend/src/components/layout/index.ts",'
        '"old_content":"export { default as Footer.styles } from \'./Footer.styles\'\\n",'
        '"new_content":"export { default as FooterStyles } from \'./Footer.styles\'\\n"}'
    )

    assert any(result.startswith('edit_file: SUCCESS: Edited') for result in results)
    assert "FooterStyles" in index_file.read_text(encoding='utf-8')
