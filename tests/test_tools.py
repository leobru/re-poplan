from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


normalize_output = load_module(
    "normalize_output", ROOT / "tools" / "normalize-output.py"
)
analyze_trace = load_module("analyze_trace", ROOT / "tools" / "analyze-trace.py")
summarize_coverage = load_module(
    "summarize_coverage", ROOT / "tools" / "summarize-coverage.py"
)
convert_koi7_lower = load_module(
    "convert_koi7_lower", ROOT / "tools" / "convert-koi7-lower.py"
)
show_poplib_catalog = load_module(
    "show_poplib_catalog", ROOT / "tools" / "show-poplib-catalog.py"
)
make_poplib = load_module("make_poplib", ROOT / "tools" / "make-poplib.py")


bemsh_poplan = load_module("bemsh_poplan", ROOT / "tools" / "bemsh-poplan.py")
bemsh_merges = load_module("bemsh_merges", ROOT / "tools" / "analyze-bemsh-merges.py")
bemsh_procedures = load_module("bemsh_procedures", ROOT / "tools" / "analyze-bemsh-procedures.py")
bemsh_calls = load_module("bemsh_calls", ROOT / "tools" / "analyze-bemsh-callstyle.py")


class BemshProcedureSurveyTests(unittest.TestCase):
    def test_call_placement_separates_procedures_without_losing_shared_metadata(self):
        survey = bemsh_calls.survey()
        modules = {m['name']: m for m in survey['modules']}
        for name in ['P03506', 'P11027', 'P12630', 'P13526', 'P17417']:
            self.assertTrue(modules[name]['left'], name)
            self.assertFalse(modules[name]['padded_right'], name)
        for name in ['P07057', 'P07073', 'P07426', 'P10456']:
            self.assertFalse(modules[name]['left'], name)
            self.assertTrue(modules[name]['padded_right'], name)
        self.assertEqual((modules['P07057']['first'], modules['P07057']['end']),
                         ('07057', '07073'))
        self.assertEqual(modules['P10456']['end'], '10527')
        self.assertTrue(modules['PSTART']['mixed'])

    def test_call_macro_preserves_left_and_right_image_calls(self):
        data = bemsh_poplan.image(ROOT/'build/poplan.bin')
        halves, _, _ = bemsh_poplan.read_listing(ROOT/'build/poplan.lst', data)
        spec = json.loads((ROOT/'bemsh/modules.json').read_text())
        actual = {row['slot'] for module in spec['modules'] if not module['archive']
                  for row in bemsh_procedures.source_rows(module) if row['op'] == 'ПВ'}
        expected = {slot for slot, op in halves.items()
                    if op in {'ПВ', 'ПВЛ'} and 0o1000 <= slot//2 < 0o33064}
        self.assertEqual(actual, expected)
        self.assertTrue(any(slot % 2 == 0 for slot in actual))
        self.assertTrue(any(slot % 2 == 1 for slot in actual))
        self.assertIn(bemsh_poplan.MACROS_SOURCE.read_text(),
                      bemsh_poplan.block("TEST СТАРТ '1'\n ПБ TEST\n ФИНИШ\n"))

    def test_dubna_source_regeneration_preserves_interfaces_and_import_owners(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            bemsh_poplan.recover_dubna(SimpleNamespace(sources=output))
            for filename in ('entry.be', 'supervisor-02.be', 'bridge.be', 'modules.json'):
                self.assertEqual((output/filename).read_bytes(),
                                 (ROOT/'bemsh/dubna'/filename).read_bytes(), filename)
            self.assertIn('P07472 ВНЕШ A07473\n', (output/'bridge.be').read_text())

    def test_extracted_procedures_keep_local_pools_and_pop_call_provenance(self):
        modules, scopes, calls = bemsh_procedures.analyze()
        by_name = {m['name']: m for m in modules}
        self.assertEqual((by_name['PCONS']['first'], by_name['PCONS']['end']),
                         ('05213', '05230'))
        self.assertEqual((by_name['PSEL']['first'], by_name['PSEL']['end']),
                         ('07107', '07142'))
        self.assertEqual((by_name['PREAD']['first'], by_name['PREAD']['end']),
                         ('06130', '06410'))
        self.assertEqual(by_name['P17624']['end'], '20073')
        self.assertEqual(by_name['PSUP']['first'], '20073')
        self.assertEqual((by_name['P16341']['first'], by_name['P16341']['end']),
                         ('16341', '16421'))
        self.assertEqual((by_name['P20110']['first'], by_name['P20110']['end']),
                         ('20110', '20144'))
        self.assertEqual(by_name['WORK03']['first'], '17571')
        self.assertEqual({r['base']: r['module'] for r in scopes
                          if r['base'] in {'05213', '07107'}},
                         {'05213': 'PCONS', '07107': 'PSEL'})
        entry = next(r for r in calls if r['entry'] == '03316')
        self.assertEqual(entry['classification'], 'POPLAN POP_ACC')
        self.assertIn('function-shaped word; provenance requires review', entry['reasons'])

    def test_reviewed_data_and_executable_zero_word_are_distinguished(self):
        modules, _, _ = bemsh_procedures.analyze()
        rows = {r['slot']: r for m in modules for r in bemsh_procedures.source_rows(m)
                if r['op'] != 'УПОТР'}
        for first, end in bemsh_poplan.REVIEWED_DATA_POOLS:
            for address in range(first, end):
                self.assertEqual(rows[address*2]['op'], 'КОНД', f'{address:05o}')
        for text in bemsh_poplan.DATA_INVENTORY['retained_code']:
            self.assertNotIn(rows[int(text, 8)*2]['op'], {'КОНД', 'КОНК', 'ПАМ'}, text)
        self.assertEqual(rows[0o15553*2]['op'], 'ЗП')
        self.assertEqual(rows[0o15553*2+1]['op'], 'ЗП')
        self.assertEqual(rows[0o20142*2]['operand'], "В'0000000000077777'")

    def test_reviewed_calls_keep_real_bases_and_dynamic_continuations(self):
        data = bemsh_poplan.image(ROOT/'build/poplan.bin')
        halves, _, _ = bemsh_poplan.read_listing(ROOT/'build/poplan.lst', data)
        modules, _, _ = bemsh_procedures.analyze()
        units = [(m['name'], m['file'], int(m['first'], 8), int(m['end'], 8), '')
                 for m in modules]
        based = bemsh_poplan.based_branches(data, halves, units)
        comparisons = [value for slot, value in based.items()
                       if 0o6623 <= slot//2 < 0o6650 and value[0] == 0o6600]
        self.assertEqual(len(comparisons), 8)
        self.assertEqual(set(comparisons), {(0o6600, 0o6657), (0o6600, 0o6660)})
        self.assertEqual(based[0o6725*2+1], (0o6734, 0o6735))
        self.assertEqual(based[0o6726*2+1], (0o6734, 0o6735))
        self.assertIn('A06734 УИА ', (ROOT/'bemsh/p06712.be').read_text())
        self.assertNotIn(0o6731*2+1, based)
        self.assertNotIn(0o25640*2+1, based)
        for address in [0o6130, 0o6131, *range(0o20057, 0o20073)]:
            self.assertNotIn(address*2, halves)
            self.assertNotIn(address*2+1, halves)
        self.assertEqual(bemsh_poplan.instruction(data[0o16344] & 0xffffff,
                         halves[0o16344*2+1], 1, slot=0o16344*2+1),
                         ' УИА RBASE(М1)')

    def test_using_accepts_local_virtual_base_but_not_variable_call_link(self):
        source = ["P16341 СТАРТ '16341'", ' ЭКВИВ (RBASE,P16341+2000)',
                  'A16341 УИА RBASE(М1)', ' СЧ A16346-RBASE(М1)',
                  'A16346 ПБ (М15)', 'A06734 МОДА', 'A06735 МОДА',
                  ' ПБ A06735-A06734(М11)']
        result = bemsh_poplan.local_using(source)
        self.assertIn(' УПОТР RBASE(М1)', result)
        self.assertIn(' СЧ A16346', result)
        self.assertIn(' ПБ A06735-A06734(М11)', result)
        self.assertNotIn(' УПОТР A06734(М11)', result)


class BemshModifierBranchTests(unittest.TestCase):
    def test_modifier_supplies_target_and_branch_register_only_supplies_condition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'bemsh').mkdir()
            (root/'bemsh/fixture.be').write_text(
                " МОДА '77162'(М1)\n* continuation\n ОТМЕН (М10)\n"
                " ПИНО (М15)\n МОДА -62(М1)\n ПИО (М16)\n"
                " МОДА '77162'(М1)\n СЧ\n ПИНО (М15)\n")
            modules = [dict(name='TEST', file='fixture.be', first='14221', end='15000')]
            rows = [dict(module='TEST', register='1', owner='PRUN6',
                         base='A15117', base_address='15117')]
            result = bemsh_merges.modifier_branches(modules, rows, root)
            self.assertEqual([r['target_address'] for r in result], ['14301', '15021'])
            self.assertEqual([r['condition_register'] for r in result], ['15', '16'])
            self.assertTrue(all(r['scope'] == 'shared-data' for r in result))

    def test_shared_pool_is_excluded_from_code_bases_but_targets_are_retained(self):
        _, dependencies, rows, _, candidates, shared = bemsh_merges.analyze()
        self.assertEqual(len(shared), 120)
        saved = [r for r in shared if r['base_address'] == '17560']
        self.assertEqual({r['target_address'] for r in saved}, {'17561', '17562'})
        self.assertTrue(all(r['access'] == 'data' for r in saved))
        self.assertFalse(any(bemsh_merges.shared_data_anchor(r) for r in rows))
        self.assertIn(0o15117, dependencies['RUN503'])
        self.assertIn(0o1200, dependencies['PREAD'])
        self.assertEqual({r['target_address'] for r in shared
                          if r['form'] == 'modifier-index-branch'},
                         {'14301', '14361', '15021'})
        self.assertFalse(any(c['modules'] == ['RUN502', 'RUN503', 'RUN504', 'PRUN6']
                             for c in candidates))

    def test_ambiguous_register_base_remains_unresolved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'bemsh').mkdir()
            (root/'bemsh/fixture.be').write_text(" МОДА '77162'(М1)\n ПИНО (М15)\n")
            modules = [dict(name='TEST', file='fixture.be', first='14221', end='15000')]
            rows = [dict(module='TEST', register='1', owner='OTHER', base=base,
                         base_address=address) for base, address in
                    [('A15117', '15117'), ('A22261', '22261')]]
            result = bemsh_merges.modifier_branches(modules, rows, root)
            self.assertEqual(result[0]['scope'], 'dynamic')
            self.assertNotIn('target_address', result[0])


class BemshExternalEntryTests(unittest.TestCase):
    def test_dictionary_properties_preserve_flags_and_relocate_only_chain(self):
        encode = bemsh_poplan.dictionary_property_constants
        word = (0o56000000 << 24) | 0o2434
        self.assertEqual(encode(0o1402, word),
                         [" КОНК М15В'560'", ' КОНК А(A02434)'])
        self.assertEqual(encode(0o2332, word),
                         [" КОНК М15В'560'", ' КОНК А(A02434)'])
        self.assertEqual(encode(0o1402, 0), [" КОНК Ф'0'", ' КОНК А(0)'])
        with self.assertRaisesRegex(ValueError, 'unknown dictionary property bits'):
            encode(0o1402, (0o56000001 << 24) | 0o2434)
        self.assertIsNone(encode(0o1401, word))
        bemsh_poplan.check_module_boundary(
            "TEST СТАРТ '1'\n КОНК В'56000000'\n КОНК А(0)\n ФИНИШ\n", 'links.be')
        with self.assertRaisesRegex(ValueError, 'fall through'):
            bemsh_poplan.check_module_boundary(
                "TEST СТАРТ '1'\n ПВ CALL(М15)\n КОНК В'56000000'\n"
                ' КОНК А(0)\n ФИНИШ\n', 'links.be')

    def test_dictionary_bucket_halves_are_symbolic_addresses(self):
        encode = bemsh_poplan.dictionary_bucket_constants
        self.assertEqual(encode(0o1200, (0o2434 << 24) | 0o1400),
                         [' КОНК А(A02434)', ' КОНК А(A01400)'])
        self.assertEqual(encode(0o1201, 0), [' КОНК А(0)', ' КОНК А(0)'])
        self.assertIsNone(encode(0o1400, 0))
        with self.assertRaisesRegex(ValueError, 'invalid dictionary bucket head'):
            encode(0o1200, 0o1401)
        bemsh_poplan.check_external_offsets(
            'PDICT ВНЕШ A01400\n КОНК А(A01400+735)\n', 'buckets.be')
        with self.assertRaisesRegex(ValueError, 'outside record'):
            bemsh_poplan.check_external_offsets(
                'PDICT ВНЕШ A01400\n КОНК А(A01400+736)\n', 'buckets.be')
        with self.assertRaisesRegex(ValueError, 'named external entry'):
            bemsh_poplan.check_external_offsets(
                'OWNER ВНЕШ ENTRY\n КОНК А(ENTRY+1)\n', 'buckets.be')

    def test_merged_dictionary_record_array_has_exact_bounds(self):
        bemsh_poplan.check_external_offsets(
            'PDICT ВНЕШ A01400\n СЧ A01400+735\n', 'dictionary-array.be')
        with self.assertRaisesRegex(ValueError, 'outside record'):
            bemsh_poplan.check_external_offsets(
                'PDICT ВНЕШ A01400\n СЧ A01400+736\n', 'dictionary-array.be')
        self.assertEqual(bemsh_poplan.data_structure_address(0o2117),
                         (0o1400, 0o2117-0o1400))
        self.assertEqual(bemsh_poplan.data_structure_address(0o2737),
                         (0o1400, 735))
        self.assertEqual(bemsh_poplan.data_structure_address(0o2740), (0o2740, 0))

    def test_dictionary_names_keep_zero_padding_and_field_boundaries(self):
        encode = bemsh_poplan.dictionary_text_constant
        self.assertEqual(encode(0o1400, int.from_bytes(b'<\0\0\0\0\0', 'big')),
                         "М40Д'<'")
        self.assertEqual(encode(0o1464, int.from_bytes(b'ATOM\0\0', 'big')),
                         "М16Д'ATOM'")
        self.assertEqual(encode(0o1514, int.from_bytes(b'CHAROU', 'big')),
                         "Д'CHAROU'")
        self.assertEqual(encode(0o2134, int.from_bytes(b'SAMEDA', 'big')),
                         "Д'SAMEDA'")
        self.assertEqual(encode(0o2664, int.from_bytes(b'ClYv\0\0', 'big')),
                         "М16Д'СЛУЖ'")
        self.assertIsNone(encode(0o1200, 0))
        self.assertIsNone(encode(0o1401, 0))
        with self.assertRaisesRegex(ValueError, 'name encoding changed'):
            encode(0o1400, int.from_bytes(b'A\0B\0\0\0', 'big'))

    def test_dictionary_tags_preserve_metadata_entry_and_syntax_code(self):
        encode = bemsh_poplan.dictionary_scalar_constant
        self.assertEqual(encode(0o1401, 0o6500000000000000), "М39В'650'")
        self.assertEqual(encode(0o1473, 0o6600707300007100),
                         "М39В'660'М24В'07073'В'07100'")
        self.assertEqual(encode(0o2037, 0o6641223600000000), "М39В'664'М24В'12236'")
        self.assertEqual(encode(0o2047, 0o6440000000002044), "М39В'644'В'02044'")
        self.assertEqual(encode(0o2223, 5), "Ф'5'")
        self.assertEqual(encode(0o2227, 6), "Ф'6'")
        self.assertIsNone(encode(0o1400, 0))
        with self.assertRaisesRegex(ValueError, 'reserved bits'):
            encode(0o1473, 0o6600707301007100)
        with self.assertRaisesRegex(ValueError, 'unknown dictionary value tag'):
            encode(0o1473, 0o7000000000000000)

    def test_free_list_array_fields_stop_before_collection_code(self):
        bemsh_poplan.check_external_offsets(
            'PCODE ВНЕШ A05504\n УИА A05504+3(М13)\n СЧ A05504+14\n',
            'free-lists.be')
        with self.assertRaisesRegex(ValueError, 'outside record'):
            bemsh_poplan.check_external_offsets(
                'PCODE ВНЕШ A05504\n СЧ A05504+15\n', 'free-lists.be')

    def test_diagnostic_numbers_are_literals_only_at_reviewed_loads(self):
        slot = 0o6776*2
        half = (0o16 << 20) | (0o24 << 15) | 0o14440
        self.assertEqual(bemsh_poplan.instruction(half, 'УИА', 0, slot=slot),
                         ' УИА E14440(М16)')
        self.assertEqual(bemsh_poplan.instruction(half, 'УИА', 0),
                         ' УИА A14440(М16)')
        with self.assertRaisesRegex(ValueError, 'diagnostic load changed'):
            bemsh_poplan.instruction(half+1, 'УИА', 0, slot=slot)

    def test_accepts_bounded_fields_of_known_external_data_records(self):
        source = ('DICT02 ВНЕШ A02020\nPDICT ВНЕШ (PDICT,)\n'
                  ' СЧ A02020+1\n ЗП A02020+3\n УИА A02020+2(М16)\n'
                  ' СЧ A02020+3-PDICT(М7)\n')
        bemsh_poplan.check_external_offsets(source, 'fields.be')
        bemsh_poplan.check_external_offsets(
            'DICT02 ВНЕШ (REC,A02020)\n СЧ REC+1\n', 'alias.be')

    def test_rejects_out_of_bounds_fields_and_code_offsets(self):
        for expression in ['A02020+4', 'A02020+10']:
            with self.assertRaisesRegex(ValueError, 'outside record'):
                bemsh_poplan.check_external_offsets(
                    'DICT02 ВНЕШ A02020\n СЧ '+expression+'\n', 'bounds.be')
        for op in ['ПБ', 'ПВ', 'ПВЛ', 'ПО', 'ПЕ', 'ПИО', 'ПИНО', 'ЦИКЛ']:
            with self.subTest(op=op):
                with self.assertRaisesRegex(ValueError, 'named external entry'):
                    bemsh_poplan.check_external_offsets(
                        'DICT02 ВНЕШ A02020\n '+op+' A02020+1\n', 'code.be')
        with self.assertRaisesRegex(ValueError, 'named external entry'):
            bemsh_poplan.check_external_offsets(
                'DICT02 ВНЕШ A02020\n МОДА A02020+1\n ПИНО (М15)\n', 'modified-code.be')

    def test_rejects_unproven_adjacent_data_cells(self):
        with self.assertRaisesRegex(ValueError, 'named external entry'):
            bemsh_poplan.check_external_offsets(
                'OWNER ВНЕШ A03272\n СЧ A03272+1\n', 'unknown.be')

    def test_compiler_chain_fields_exclude_adjacent_executable_word(self):
        bemsh_poplan.check_external_offsets(
            'PCMP1 ВНЕШ A04463\n МОДА A04463+1\n СЧ\n', 'chain.be')
        with self.assertRaisesRegex(ValueError, 'outside record'):
            bemsh_poplan.check_external_offsets(
                'PCMP1 ВНЕШ A04463\n СЧ A04463+2\n', 'chain.be')
        self.assertEqual(bemsh_poplan.data_structure_address(0o4462), (0o4462, 0))
        self.assertEqual(bemsh_poplan.data_structure_address(0o4464), (0o4463, 1))

    def test_rejects_calls_and_conditionals_at_module_end(self):
        for tail in [' СЧ (М3)', ' ПИО TARGET(М3)', ' ПИНО TARGET(М3)',
                     ' ПВ TARGET(М15)\n ПАМ 0',
                     ' ПВ TARGET(М15)\n КОНК В\'02200000\'',
                     ' ПВ TARGET(М15)\nPARAM КОНД 0']:
            with self.subTest(tail=tail):
                with self.assertRaisesRegex(ValueError, 'fall through'):
                    bemsh_poplan.check_module_boundary('TEST СТАРТ 0\n'+tail+'\n ФИНИШ\n', 'test.be')

    def test_accepts_constant_pools_and_unconditional_transfers(self):
        for tail, kind in [('CELL КОНД 0', 'data'), (' СЧ CELL\n ПБ (М15)', 'transfer'),
                           (' ПБ TARGET\n ПАМ 0', 'transfer'),
                           (' ПБ TARGET\n КОНК В\'02200000\'', 'transfer'),
                           ('ST ВНЕШД STOP*\n ПВ ST(М15)\nCELL КОНД 0', 'data')]:
            with self.subTest(tail=tail):
                self.assertEqual(bemsh_poplan.check_module_boundary(
                    'TEST СТАРТ 0\n'+tail+'\n ФИНИШ\n', 'test.be'), kind)

    def test_local_using_preserves_absolute_and_external_operands(self):
        source = ['TEST СТАРТ 0', 'OWNER ВНЕШ EXTERNAL',
                  'BASE УИА BASE(М10)', ' СЧ CELL-BASE(М10)',
                  ' ЗП EXTERNAL-BASE(М10)', ' МОДА CELL',
                  ' СЧ CELL-BASE(М10)', ' СЛИА CELL-BASE(М10)',
                  'CELL КОНД 0', ' ФИНИШ']
        result = bemsh_poplan.local_using(source)
        self.assertIn(' УПОТР BASE(М10)', result)
        self.assertEqual(result.count(' СЧ CELL'), 2)
        self.assertIn(' ЗП EXTERNAL-BASE(М10)', result)
        self.assertIn(' СЛИА CELL-BASE(М10)', result)
        self.assertEqual(result[result.index(' МОДА CELL')-1], ' ОТМЕН (М10)')
        self.assertEqual(result[result.index('CELL КОНД 0')-1], ' ОТМЕН (М10)')
        self.assertEqual(bemsh_poplan.local_using(result), result)

    def test_rejects_offsets_for_macro_and_native_imports(self):
        declarations = ["OWNER ВНЕШ ENTRY,(ALIAS,OTHER)",
                        "ENTRY ВНЕШН OWNER.ENTRY", "ENTRY ВНЕШД ENTRY*"]
        for declaration in declarations:
            for expression in ["ENTRY+3", "ENTRY-'3'", "3+ENTRY"]:
                with self.subTest(declaration=declaration, expression=expression):
                    with self.assertRaisesRegex(ValueError, 'named external entry'):
                        bemsh_poplan.check_external_offsets(
                            declaration+'\n ПБ '+expression+'\n', 'fixture.be')
        with self.assertRaises(ValueError):
            bemsh_poplan.check_external_offsets(
                'OWNER ВНЕШ (LOCAL,ENTRY)\n ПБ LOCAL+1\n', 'alias.be')

    def test_accepts_named_entries_and_local_data_offsets(self):
        bemsh_poplan.check_external_offsets(
            'OWNER ВНЕШ (OWNER,),ENTRY\n ПБ ENTRY\n ПБ OWNER\n'
            ' МОДА BUFFER+13\n СДА 64+24\n* ENTRY+3\n', 'fixture.be')

    def test_rejects_external_register_base_and_numeric_branch(self):
        with self.assertRaisesRegex(ValueError, 'external register base'):
            bemsh_poplan.check_external_offsets(
                "OWNER ВНЕШ BASE\n УИА BASE(М1)\n НТЖ VALUE\n ПБ '15'(М1)\n", 'indexed.be')
        bemsh_poplan.check_external_offsets(
            "OWNER ВНЕШ BASE\n УИА BASE(М1)\n ПБ TARGET-BASE(М1)\n", 'named.be')

    def test_rejects_numeric_branch_with_a_local_or_unknown_base(self):
        for prefix in ['', 'LOCAL УИА LOCAL(М2)\n']:
            with self.subTest(prefix=prefix):
                with self.assertRaisesRegex(ValueError, 'indexed target'):
                    bemsh_poplan.check_external_offsets(prefix+" ПЕ '230'(М2)\n", 'local.be')

    def test_all_checked_in_sources_use_named_external_entries(self):
        for path in (ROOT/'bemsh').rglob('*.be'):
            with self.subTest(source=path):
                bemsh_poplan.check_external_offsets(path.read_text(), str(path))

    def test_all_checked_in_module_ends_are_closed(self):
        for path in (ROOT/'bemsh').rglob('*.be'):
            with self.subTest(source=path):
                bemsh_poplan.check_module_boundary(path.read_text(), str(path))


class NormalizeOutputTests(unittest.TestCase):
    def test_removes_session_framing(self):
        text = (
            "\ufeffПОПЛАН 2.1  ВРЕМЯ 12.34.56    ДОБРЫЙ ДЕНЬ\n"
            "::::\n"
            ":program output\n"
            ":\n"
            "ВЫХОД 12.34.57   ВРЕМЯ СЕАНСА 00.00.01\n"
            "ВСЕГО ВАМ ДОБРОГО\n"
        )
        self.assertEqual(normalize_output.normalize(text), "program output\n")


class ConvertKoi7LowerTests(unittest.TestCase):
    def test_converts_requested_koi7_range(self):
        self.assertEqual(
            convert_koi7_lower.convert("abcxyz ABC [] `{|}~"),
            "АБЦЬЫЗ ABC [] ЮШЭЩЧ",
        )


class ShowPoplibCatalogTests(unittest.TestCase):
    def test_finds_and_renders_catalog(self):
        directory_size = 7
        words = [0] * (7 * show_poplib_catalog.WORDS_PER_ZONE)
        words[:7] = [
            show_poplib_catalog.HEADER_VALUE | directory_size,
            2,
            1,
            int.from_bytes(bytes((0o60, 0o56, 0o60, 0o104, 0o102, 0o42)),
                           "big"),
            int.from_bytes(bytes((0o100, 0o56, 0o111, 0o107, 0o110, 0o17)),
                           "big"),
            0o7,
            9172,
        ]
        words[6 * show_poplib_catalog.WORDS_PER_ZONE + 0o12] = (
            show_poplib_catalog.OVERLAY_SIGNATURE
        )

        catalogs = show_poplib_catalog.find_catalogs(words)
        output = show_poplib_catalog.render(
            Path("poplib.bin"), 7 * show_poplib_catalog.ZONE_BYTES, catalogs
        )

        self.assertEqual(len(catalogs), 1)
        self.assertEqual(catalogs[0].records[0].user, "POPLIB")
        self.assertEqual(catalogs[0].records[0].name, "FOURS")
        self.assertIn("POPLIB  FOURS   0007  0010  9172", output)

    def test_rejects_inconsistent_directory_size(self):
        words = [0] * (7 * show_poplib_catalog.WORDS_PER_ZONE)
        words[:3] = [
            show_poplib_catalog.HEADER_VALUE | 3,
            2,
            1,
        ]
        words[6 * show_poplib_catalog.WORDS_PER_ZONE + 0o12] = (
            show_poplib_catalog.OVERLAY_SIGNATURE
        )
        with self.assertRaisesRegex(
                show_poplib_catalog.CatalogError, "records require 7"):
            show_poplib_catalog.find_catalogs(words)


class MakePoplibTests(unittest.TestCase):
    def test_restores_unicode_cyrillic_to_internal_koi7(self):
        self.assertEqual(
            make_poplib.encode_source("ФУНКЦИЯ\n".encode()),
            b"funkciq\012",
        )

    def test_library_names_use_poplan_six_character_word(self):
        self.assertEqual(
            make_poplib.name_word("MEMOFNS"),
            make_poplib.name_word("MEMOFN"),
        )


class AnalyzeTraceTests(unittest.TestCase):
    def analyze(self, text: str):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            return analyze_trace.analyze(Path(stream.name))

    def test_counts_calls_and_detects_nested_call(self):
        result = self.analyze(
            "01000: vjm 02000(15) (=0) r[15]=00000\n"
            "02000: vjm 03000(15) (=0) r[15]=01000\n"
            "03000: uj  (15) (=0) r[15]=02001\n"
            "02001: uj  (15) (=0) r[15]=01001\n"
            "01001: *74 (=0)\n"
        )

        self.assertEqual(result.targets[0o2000].calls, 1)
        self.assertTrue(result.targets[0o2000].nested_call_observed)
        self.assertFalse(result.targets[0o3000].nested_call_observed)

    def test_utc_link_return_does_not_absorb_caller_calls(self):
        result = self.analyze(
            "01000: vjm 02000(15) (=0) r[15]=00000\n"
            "02000: utc (15) (=0) r[15]=01001\n"
            "02000: vzm 01001(16) (=0) r[16]=00000\n"
            "01001: vjm 03000(15) (=0) r[15]=01001\n"
            "03000: uj  (15) (=0) r[15]=01002\n"
            "01002: *74 (=0)\n"
        )

        self.assertFalse(result.targets[0o2000].nested_call_observed)


class SummarizeCoverageTests(unittest.TestCase):
    def test_combines_halves_and_counts_exclusive_words(self):
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory) / "first.cov"
            second_path = Path(directory) / "second.cov"
            first_path.write_text(
                "01000: L \n01001: LR\n01002: --\n", encoding="ascii"
            )
            second_path.write_text(
                "01000:  R\n01001: --\n01002: LR\n", encoding="ascii"
            )

            first = summarize_coverage.read_coverage(first_path)
            second = summarize_coverage.read_coverage(second_path)
            report = summarize_coverage.render([first, second])

        self.assertEqual(first.words, {0o1000, 0o1001})
        self.assertEqual(first.left, {0o1000, 0o1001})
        self.assertEqual(first.right, {0o1001})
        self.assertIn("| `first.cov` | 2 | 2 | 2 | 1 | 1 |", report)
        self.assertIn("| `second.cov` | 2 | 2 | 1 | 2 | 1 |", report)
        self.assertIn("Union word addresses: 3", report)


if __name__ == "__main__":
    unittest.main()
