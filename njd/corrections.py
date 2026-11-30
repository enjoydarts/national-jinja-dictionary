"""Evidence-backed overlays; acquired names/readings remain immutable."""
import copy
import re
import unicodedata
from datetime import datetime
from urllib.parse import urlsplit
from njd.normalize import normalize_reading, compare_address_units
from njd.municipalities import (
    FUJIYOSHIDA_RESIDENCE_PROOF, ISAHAYA_LOCALITY_PROOF, municipal_comparison_address,
)
from njd.locations import raw_address, _redirect_authority, _reference_in_scope, _hash, _date, _plain
from njd.corporate_aza import PROOF_KIND as REGISTERED_TOWN_PROOF, registered_town_matches
from njd.nantan_identity import PROOF_KIND as NANTAN_PROOF, nantan_reference_matches

_UJITAWARA_KOAZA_PROOF = 'ujitawara_documented_koaza_marker'
_UJITAWARA_WITNESS_HOSTS = {'ujitawara-kyoto.com', 'www.town.ujitawara.kyoto.jp', 'www.kyoto-be.ne.jp'}
# Published locality spellings and whole parcels, with sources in docs/DATA.md.
_PUBLISHED_PARCEL_SPELLINGS = {
    ('19', '笛吹市', '熊野神社', '笛吹市八代町北字竹之内1615'): '笛吹市八代町北1615',
    ('19', '南都留郡富士河口湖町', '諏訪神社', '南都留郡富士河口湖町精進西入84'):
        '南都留郡富士河口湖町精進84',
    ('20', '佐久市', '諏訪神社', '佐久市大字本新町49'): '佐久市本新町砂原49',
    ('20', '佐久市', '諏訪神社', '佐久市協和字蛇山6218'): '佐久市協和6218',
    ('20', '佐久市', '諏訪神社', '佐久市大字協和字宮久保650'): '佐久市協和650',
    ('20', '佐久市', '諏訪神社', '佐久市大字協和字伊咋田6694'): '佐久市協和6694',
    ('20', '佐久市', '諏訪神社', '佐久市大字協和字小平1319'): '佐久市協和1319',
    ('20', '佐久市', '諏訪神社', '佐久市大字下越字後田519'): '佐久市下越519',
    ('20', '下伊那郡大鹿村', '大磧神社', '下伊那郡大鹿村大字大河原字森下3402'):
        '下伊那郡大鹿村大字大河原3402',
    ('26', '福知山市', '天満神社', '福知山市上天津81.82.83.84合地'):
        '福知山市字上天津81・82・83・84番地合地',
    ('26', '南丹市', '八幡神社', '南丹市八木町池上北谷11-1'): '南丹市八木町池上北谷11番地ノ1',
    ('39', '四万十市', '天神社', '四万十市西土佐江川﨑2432'): '四万十市西土佐江川崎2432',
    ('39', '四万十市', '鷣神社', '四万十市西土佐江川﨑2972'): '四万十市西土佐江川崎2972',
    ('40', '柳川市', '日吉神社', '柳川市田脇947番地・946番地合併'): '柳川市田脇946・947',
    ('26', '亀岡市', '八幡宮社', '亀岡市曽我部町西條丙中垣内1-1'): '亀岡市曽我部町西条丙中垣内1-1',
    ('26', '亀岡市', '若宮神社', '亀岡市曽我部町南條中荒水代4'): '亀岡市曽我部町南条中荒水代4',
    ('37', '高松市', '三社神社', '高松市花宮町929'): '高松市花ノ宮町929',
    ('39', '香美市', '仁井田神社', '香美市香北町梅久保1230番地ロ'):
        '香美市香北町梅久保字向田1230番地ロ',
    ('42', '五島市', '神﨑神社', '五島市岐宿町川原字神﨑3482'): '五島市岐宿町川原字神崎3482',
    ('42', '平戸市', '淀姫神社', '平戸市大島村大字大島西宇戸免字石原1568'):
        '平戸市大島村西宇戸字石原1568',
    ('42', '壱岐市', '八坂神社', '壱岐市郷ノ浦町郷ノ浦313番地・314'): '壱岐市郷ノ浦町郷ノ浦313・314',
    ('42', '南松浦郡新上五島町', '蛭子神社', '南松浦郡新上五島町町飯ノ瀬戸郷10'):
        '南松浦郡新上五島町飯ノ瀬戸郷10',
    ('42', '南松浦郡新上五島町', '山神社', '南松浦郡新上五島町船崎郷字色摩245'):
        '南松浦郡新上五島町船崎郷色摩245',
    ('42', '南松浦郡新上五島町', '琴平神社', '南松浦郡新上五島町小串郷字園山467'):
        '南松浦郡新上五島町小串郷467',
    ('42', '南松浦郡新上五島町', '天満神社', '南松浦郡新上五島町岩瀬浦郷字杉ノ本642-2'):
        '南松浦郡新上五島町岩瀬浦郷642-2',
    ('42', '南松浦郡新上五島町', '塩竃神社', '南松浦郡新上五島町船崎郷字色摩247'):
        '南松浦郡新上五島町船崎郷247',
    ('42', '南松浦郡新上五島町', '潮目天満神社', '南松浦郡新上五島町七目郷字宮の下144'):
        '南松浦郡新上五島町七目郷144',
    ('42', '南松浦郡新上五島町', '大王神社', '南松浦郡新上五島町東神ノ浦郷字鯛の浦道脇266'):
        '南松浦郡新上五島町東神ノ浦郷266',
    ('19', '北杜市', '天神社', '北杜市武川町柳澤2351'): '北杜市武川町柳沢2351',
    ('20', '長野市', '諏訪社', '長野市松代町西條3161'): '長野市松代町西条3161',
    ('20', '長野市', '八幡神社', '長野市大字石渡字宮澤411'): '長野市大字石渡字宮沢411',
    ('20', '上田市', '葦原渕神社', '上田市下之條字若宮919'): '上田市下之条字若宮919',
    ('20', '上田市', '宮川神社', '上田市中之條字宮方586'): '上田市中之条字宮方586',
    ('20', '上田市', '須々岐神社', '上田市下之條字須々貴山1880'): '上田市下之条字須々貴山1880',
    ('20', '木曽郡南木曽町', '諏訪神社', '木曽郡南木曽町吾妻字廣瀬4441'): '木曽郡南木曽町吾妻字広瀬4441',
    ('20', '諏訪郡富士見町', '大理神社', '諏訪郡富士見町落合字澤良平12219'): '諏訪郡富士見町落合字沢良平12219',
    ('20', '上伊那郡南箕輪村', '日光社月光社合殿', '南箕輪村字澤尻8309'): '南箕輪村字沢尻8309',
    ('20', '上伊那郡辰野町', '神明神社', '上伊那郡辰野町大字伊那富字日向9610'):
        '上伊那郡辰野町大字伊那富日向9610',
    ('20', '上伊那郡辰野町', '鎮大神社', '上伊那郡辰野町大字沢底字ワゴ1856'):
        '上伊那郡辰野町大字沢底1856',
    ('20', '上田市', '篠井神社', '上田市古里字篠井窪1000番地イ'): '上田市古里字篠井窪1000-イ',
    ('20', '上田市', '大屋神社', '上田市大屋字南遠河原506'): '上田市大屋南遠河原506',
    ('20', '佐久市', '平井神社', '佐久市大字根岸字滝丿山4860'): '佐久市根岸字滝ノ山4860',
}
_KYOTO_GLYPH_PARCELS = {
    ('与謝郡与謝野町岩屋森谷763', '阿知江𡶌部神社'): (
        '与謝郡与謝野町字岩屋小字森谷763', '4130005009689', '00038800'),
    ('舞鶴市南田辺小字二の丸8', '鸕鷀神社'): (
        '舞鶴市字南田辺小字二の丸8', '4130005011587', '00038865'),
}


def _kyoto_glyph_parcel(value, ref, facility, changes):
    acquired = facility.get('address')
    surface = changes.get('surface')
    documented = _KYOTO_GLYPH_PARCELS.get((acquired, surface))
    if not documented or ref.get('name_raw') != surface:
        return value
    registered, corporation, image_id = documented
    if value == registered and ref.get('source_kind') == 'government_corporate_registry_glyph':
        base = 'https://www.houjin-bangou.nta.go.jp'
        profile = ref.get('registry_profile')
        image = ref.get('image_review')
        if (isinstance(profile, dict) and isinstance(image, dict)
                and ref.get('url') == profile.get('url') == base+'/henkorireki-johoto.html?selHouzinNo='+corporation
                and ref.get('page_hash') == profile.get('page_hash') and _hash(ref.get('page_hash'))
                and ref.get('address_raw') == profile.get('address_raw')
                and profile.get('image_id') == image.get('image_id') == image_id
                and image.get('url') == base+'/image?imageid='+image_id
                and _hash(image.get('page_hash')) and image.get('visual_reviewed') is True
                and image.get('printed_text') == surface):
            return acquired
    if (surface == '鸕鷀神社' and value == '舞鶴市南田辺8' and ref.get('source_kind') == 'independent_field_article'
            and ref.get('url') == 'https://www.buccyake-kojiki.com/archives/1066702507.html'
            and _hash(ref.get('page_hash')) and isinstance(ref.get('excerpt'),str)
            and '城内の二の丸に奉斎され' in ref['excerpt']):
        return acquired
    return value


def _url(value):
    if not isinstance(value,str):return False
    try:return urlsplit(value).scheme in ('http','https') and bool(urlsplit(value).hostname)
    except (TypeError,ValueError):return False


def discovery_only(value):
    """The user designated this directory for finding candidates, not evidence."""
    if not isinstance(value,str):return False
    try:host=(urlsplit(value).hostname or '').lower().rstrip('.')
    except ValueError:return False
    return host=='jinja-net.jp' or host.endswith('.jinja-net.jp')


def _comparison(value):
    """Matching only. Never writes normalized text to acquired/output fields."""
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',value or ''))


def _literal_reference_address(ref):
    """Retain separately printed CSV columns, without inventing a quotation."""
    parts=ref.get('address_components');excerpt=ref.get('excerpt','')
    if parts is None:
        return bool(ref.get('address_raw')) and ref['address_raw'] in excerpt
    columns=('都道府県名','市区町村名','住所')
    if (ref.get('source_kind')!='municipal_open_data' or not isinstance(parts,dict)
        or set(parts)!=set(columns) or type(ref.get('csv_row')) is not int
        or ref['csv_row']<2 or not _hash(ref.get('page_hash'))
        or not _plain(ref.get('locator'))):return False
    if any(not _plain(parts[k]) or k+'='+parts[k] not in excerpt for k in columns):return False
    return ref.get('address_raw')==''.join(parts[k] for k in columns)


def _subject_profile_link(ref,facility,proof):
    """Require recorded observations, not a guessed URL or a nearby-site link."""
    link=proof.get('subject_link')
    if not isinstance(link,dict):return False
    locator=link.get('locator')
    if (link.get('relation')!='subject_agency_profile' or
        not isinstance(locator,str) or not locator.strip() or
        link.get('reference_url')!=ref.get('url') or
        link.get('reference_page_hash')!=ref.get('page_hash')):return False
    def digest(value):return isinstance(value,str) and bool(re.fullmatch(r'[0-9a-f]{64}',value))
    if not digest(ref.get('page_hash')) or not digest(facility.get('page_hash')):return False
    href=link.get('href');target=facility.get('listing_url')
    if not _url(href) or not _url(target):return False
    before=urlsplit(href);after=urlsplit(target)
    # The only permitted redirect is the observed HTTP -> HTTPS upgrade of
    # the very same profile. No host/path/query substitution or credentials.
    if (before.username or before.password or after.username or after.password or
        before.fragment or after.fragment or
        (before.netloc,before.path,before.query)!=(after.netloc,after.path,after.query)):
        return False
    chain=link.get('responses')
    if not isinstance(chain,list) or len(chain) not in (1,2):return False
    if any(not isinstance(r,dict) for r in chain):return False
    if chain[0].get('url')!=href:return False
    for r in chain:
        if not digest(r.get('page_hash')):return False
        try:observed=datetime.fromisoformat(r.get('fetched_at',''))
        except (TypeError,ValueError):return False
        if observed.tzinfo is None:return False
    if len(chain)==2:
        if (before.scheme!='http' or after.scheme!='https' or
            chain[0].get('status') not in (301,302,307,308) or
            chain[0].get('location')!=target):return False
    elif href!=target:return False
    last=chain[-1]
    return (last.get('url')==target and last.get('status')==200 and
            last.get('page_hash')==facility['page_hash'])


def _additional_aza_matches(actual,expected,ref,facility):
    proof=ref.get('address_identity_proof')
    if not isinstance(proof,dict) or proof.get('kind')!='additional_aza_with_subject_link':return False
    extra=proof.get('added_aza_raw')
    if not isinstance(extra,str) or not re.fullmatch(r'(?:小字|字)[\u3400-\u9fff々〆ヶぁ-ゖァ-ヺー]+',extra):return False
    parcel=re.fullmatch(r'(.+?)([0-9]+(?:-[0-9]+)*)',expected)
    if not parcel or actual!=parcel[1]+extra+parcel[2]:return False
    return _subject_profile_link(ref,facility,proof)


def _nagano_booklet_address(ref,facility,entry):
    proof=ref['address_identity_proof']
    visual=ref.get('visual_review')
    if (facility.get('source_key')!='nagano' or facility.get('prefecture_code')!='20'
        or ref.get('source_kind')!='official_agency_booklet' or ref.get('reading_scope')!='full_name'
        or ref.get('name_raw')!=facility.get('listed_name') or not _url(ref.get('url'))
        or not _url(facility.get('listing_url')) or not _plain(ref.get('locator'))
        or not _plain(facility.get('address')) or not _plain(ref.get('address_raw'))
        or not _hash(ref.get('page_hash')) or not isinstance(visual,dict) or not _hash(visual.get('image_sha256'))):
        return None
    source=urlsplit(ref['url'])
    listing=urlsplit(facility['listing_url'])
    if (source.scheme!='https' or source.netloc!='www.nagano-jinjacho.jp'
        or listing.netloc!=source.netloc or source.query or source.fragment
        or not re.fullmatch(r'/_userdata/[A-Za-z0-9_-]+\.pdf',source.path)):
        return None
    original=re.fullmatch(r'.+?([0-9０-９]+(?:-[0-9０-９]+)*)',facility.get('address',''))
    printed=re.fullmatch(r'(.+?)([〇一二三四五六七八九]+(?:[-‐][〇一二三四五六七八九]+)*)',ref.get('address_raw',''))
    digest=entry.get('source_hash')
    if (not original or not printed or not _hash(digest) or facility.get('source_hash')!=digest
        or proof!=dict(kind='nagano_booklet_terminal_digits',expected_source_hash=digest,
            reference_page_hash=ref['page_hash'],original_number_raw=original[1],reference_number_raw=printed[2])):
        return None
    numeric=printed[2].translate(str.maketrans('〇一二三四五六七八九‐','0123456789-'))
    if numeric!=_comparison(original[1]):return None
    return printed[1]+numeric


def _ujitawara_koaza_matches(ref, facility, entry, changes):
    """Compare documented marker omission without changing the printed address."""
    proof = ref['address_identity_proof']
    witness = proof.get('municipality_witness')
    acquired = facility.get('address')
    digest = entry.get('source_hash')
    if (set(changes) != {'reading'} or entry.get('status') == 'excluded'
            or facility.get('source_key') != 'kyoto' or facility.get('prefecture_code') != '26'
            or facility.get('municipality') != '綴喜郡宇治田原町'
            or ref.get('name_raw') != facility.get('listed_name')
            or ref.get('reading_scope') != 'full_name'
            or not _hash(digest) or facility.get('source_hash') != digest
            or proof.get('expected_source_hash') != digest or proof.get('agency_address_raw') != acquired
            or not _hash(ref.get('page_hash')) or proof.get('reference_page_hash') != ref['page_hash']
            or not isinstance(witness, dict) or witness.get('name_raw') != ref['name_raw']
            or not _hash(witness.get('page_hash')) or witness['page_hash'] == ref['page_hash']
            or not _date(witness.get('checked_at')) or not _url(witness.get('url'))
            or witness['url'] == ref.get('url')
            or not _plain(witness.get('locator')) or not _plain(witness.get('excerpt'))):
        return False
    authority = urlsplit(witness['url'])
    if authority.scheme != 'https' or authority.netloc not in _UJITAWARA_WITNESS_HOSTS:
        return False
    source_address, witness_address = ref.get('address_raw'), witness.get('address_raw')
    if (not all(_plain(s) for s in (acquired, source_address, witness_address))
            or witness_address not in witness['excerpt'] or witness['name_raw'] not in witness['excerpt']):
        return False

    def municipal_part(value):
        text = _comparison(value).removeprefix('京都府').removeprefix('綴喜郡')
        text = re.sub(r'(?<=\d)(?:番(?:地)?(?:の)?|の)(?=\d)', '-', text)
        return re.sub(r'(?<=\d)(?:番地|番)$', '', text)

    locality = r'[\u3400-\u9fffぁ-ゖァ-ヶ々〆ー]+?'
    expected = municipal_part(acquired)
    parts = re.fullmatch(rf'宇治田原町大字({locality})小字({locality})([0-9]+(?:-[0-9]+)*)', expected)
    if not parts:
        return False
    oaza, koaza, parcel = parts.groups()
    area = f'宇治田原町大字{oaza}小字{koaza}'
    return (municipal_part(source_address) == f'宇治田原町{oaza}{koaza}{parcel}'
            and municipal_part(witness_address) in (area, expected))


def _reference_matches(ref,facility,entry,changes):
    registered_variant = 'registered_name_variant' in ref
    if registered_variant and (set(changes)!={'reading'} or entry.get('status')=='excluded'):
        return False
    names={_comparison(facility.get('listed_name')),_comparison(entry.get('surface')),
           _comparison(changes.get('surface'))}-{''}
    strict_registered_address=False
    if registered_variant or _comparison(ref.get('name_raw')) not in names:
        from njd.corporate import bound_registered_shrine_name
        bound_name=bound_registered_shrine_name(ref)
        if (not bound_name and not registered_variant and set(changes)=={'reading'}
            and entry.get('status')!='excluded' and facility.get('source_key')=='kumamoto'):
            from njd.kumamoto_location import yamato_registered_shrine_name
            bound_name=yamato_registered_shrine_name(ref,facility)
        if _comparison(bound_name) not in names:return False
        strict_registered_address=True
        if not re.search('[0-9０-９]',facility.get('address','')) or not re.search('[0-9０-９]',ref.get('address_raw','')):return False
    def address(value):
        value=re.sub(r'^〒\d{3}-\d{4}','',_comparison(value))
        value=value.removeprefix(facility.get('prefecture',''))
        if facility.get('prefecture_code')=='37' and facility.get('municipality')=='丸亀市':
            # The city records this locality as 三条町. Keep the parcel comparison exact.
            value=re.sub(r'^丸亀市三條町(?=\d)','丸亀市三条町',value)
        if facility.get('prefecture_code')=='26' and facility.get('municipality')=='木津川市':
            # The municipal address table assigns 平尾 to the former 山城町.
            value=re.sub(r'^木津川市山城町平尾里屋敷(?=\d)','木津川市平尾里屋敷',value)
        if facility.get('prefecture_code')=='26' and facility.get('municipality')=='京丹後市':
            # The published addresses use 小字 as a marker for these named localities.
            for district, subdistrict in (('峰山町鱒留', '大成'), ('峰山町泉', '奥山'), ('網野町生野内', '下大クゴ')):
                value=re.sub(rf'^(京丹後市{district})小字(?={subdistrict} ?\d)',r'\1',value)
        if facility.get('prefecture_code')=='40':
            # Use the published street spellings in these two Kitakyushu wards.
            value=re.sub(r'^北九州市八幡西区浅川日の峰(?=\d)','北九州市八幡西区浅川日の峯',value)
            value=re.sub(r'^北九州市八幡東区春ノ町(?=\d)','北九州市八幡東区春の町',value)
            if (facility.get('listed_name')=='八坂神社' and set(changes)=={'reading'}
                and value=='福岡市西区元岡26411'):
                # The corporate record and the independent site article show this branch.
                value='福岡市西区元岡2641-1'
        if facility.get('prefecture_code')=='42':
            # The Sasebo town directory uses 高梨町. Compare complete parcels.
            value=re.sub(r'^佐世保市髙梨町(?=\d)','佐世保市高梨町',value)
        value=compare_address_units(value)
        # The town's own ordinances use both spellings (docs/DATA.md).
        # Compare only this Kochi municipality, with a literal parcel present.
        # Never rewrite stored text, shrine names, or a locality elsewhere.
        if facility.get('prefecture_code')=='39' and facility.get('prefecture')=='高知県':
            value=re.sub(r'^(高岡郡)?檮原町(?=.*[0-9])',r'\1梼原町',value)
            # Compare the separators while keeping the ordered numbers and 合番地.
            value=re.sub(r'(?<=\d)(?:番地)?[.・](?=\d+合?番地$)','・',value)
            if (facility.get('municipality') == '室戸市' and facility.get('listed_name') == '惠美須神社'
                and set(changes) == {'reading'} and value == '室戸市元米ケ谷西甲2737番地15'):
                # The current registry and the MLIT locality use 米ヶ谷西.
                value = '室戸市元米ヶ谷西甲2737番地15'
        # Compare both endpoints of an explicitly marked parcel range.
        value = re.sub(r'自([0-9]+)(?:番地)?[.・]?至([0-9]+)(?:番地)?$', r'自\1至\2', value)
        value=re.sub(r'(?<=\d)[−‐‑‒–—―](?=\d)','-',value)
        # Preserve the literal kana in a parcel branch such as 2番地-イ.
        value=re.sub(r'(?<=\d)(?:番地)?[−‐‑‒–—―-](?=[ァ-ヶ]$)','-',value)
        value=re.sub(r'(?<=\d)丁目(?=\d)','-',value)
        value=re.sub(r'(?<=\d)番(?:地)?(?:の)?(?=\d)','-',value)
        value=re.sub(r'(?<=\d)(?:番地|番|号)$','',value)
        value=re.sub(r'(?<=\d)の(?=\d)','-',value)
        if set(changes) == {'reading'}:
            locality = (facility.get('prefecture_code'), facility.get('municipality'), facility.get('listed_name'))
            value = _PUBLISHED_PARCEL_SPELLINGS.get((*locality, value), value)
        if facility.get('prefecture_code') == '26' and 'surface' in changes:
            value = _kyoto_glyph_parcel(value, ref, facility, changes)
        if facility.get('prefecture_code') == '19' and set(changes) == {'reading'}:
            # The Minobu histories locate these shrines on the registered parcels.
            minobu_addresses = {
                ('十二天神社', '南巨摩郡身延町下八木沢字太田43'): '南巨摩郡身延町下八木沢43',
                ('山神社', '南巨摩郡身延町上八木沢宮之前18'): '南巨摩郡身延町上八木沢18',
                ('諏訪神社', '南巨摩郡身延町古関宮ノ平1382'): '南巨摩郡身延町古関1382',
            }
            value = minobu_addresses.get((facility.get('listed_name'), value), value)
        if (facility.get('prefecture_code')=='26' and facility.get('listed_name')=='阿良須神社'
            and set(changes)=={'reading'} and value=='舞鶴市大字小倉小字フル宮13'):
            # The shrine sign and the journal differ in the locality markers.
            return '舞鶴市小倉フル宮13'
        if (facility.get('prefecture_code')=='37' and facility.get('listed_name')=='幡羅八幡神社'
            and set(changes)=={'reading'} and value=='高松市牟礼町原井手東651'):
            # The prefecture documents 井手東 within 牟礼町原 at this locality.
            return '高松市牟礼町原651'
        if (facility.get('prefecture_code')=='47' and facility.get('listed_name')=='宮古神社'
            and set(changes)=={'reading'} and value=='宮古島市平良市西里5-1'):
            # The agency's own link leads to the shrine at this single parcel.
            return '宮古島市平良字西里5-1'
        return value.replace('大字','')
    def county(value):
        # A 市/区 before 郡 belongs to the municipality/locality, not an
        # omitted county. 高市郡 and 余市郡 are actual county names containing
        # 市 (official prefectural references are recorded in docs/DATA.md).
        match=re.match(r'((?:高市|余市|[^都道府県市区]+?)郡)(.+)',value)
        return match.groups() if match else ('',value)
    proof=ref.get('address_identity_proof')
    if isinstance(proof,dict) and proof.get('kind')==REGISTERED_TOWN_PROOF:
        return registered_town_matches(ref,facility,entry,changes)
    if isinstance(proof,dict) and proof.get('kind')==_UJITAWARA_KOAZA_PROOF:
        return _ujitawara_koaza_matches(ref,facility,entry,changes)
    if isinstance(proof, dict) and proof.get('kind') == NANTAN_PROOF:
        return nantan_reference_matches(ref, facility, entry, changes)
    if isinstance(proof, dict) and proof.get('kind') in (ISAHAYA_LOCALITY_PROOF, FUJIYOSHIDA_RESIDENCE_PROOF):
        if set(changes) != {'reading'} or entry.get('status') == 'excluded' or ref.get('reading_scope') != 'full_name':
            return False
        mapped = municipal_comparison_address(ref, facility, entry)
        return mapped is not None and address(mapped) == address(ref['address_raw'])
    if isinstance(proof,dict) and proof.get('kind')=='nagano_booklet_terminal_digits':
        matched=_nagano_booklet_address(ref,facility,entry)
        if set(changes)!={'reading'} or matched is None:return False
        reference_address=address(matched)
    elif 'article_address_context' in ref:
        from njd.article_context import article_context_address
        contextual=article_context_address(ref,facility)
        if set(changes)!={'reading'} or entry.get('status')=='excluded' or contextual is None:return False
        reference_address=address(contextual)
    elif 'booklet_address_context' in ref:
        from njd.booklet_context import booklet_context_address
        contextual=booklet_context_address(ref,facility)
        if set(changes)!={'reading'} or entry.get('status')=='excluded' or contextual is None:return False
        reference_address=address(contextual)
    elif 'csv_address_context' in ref:
        from njd.csv_context import csv_context_address
        contextual=csv_context_address(ref,facility)
        if set(changes)!={'reading'} or entry.get('status')=='excluded' or contextual is None:return False
        reference_address=address(contextual)
    elif 'document_address_context' in ref:
        from njd.document_context import document_context_address
        contextual=document_context_address(ref,facility)
        if (set(changes)!={'reading'} or entry.get('status')=='excluded'
            or contextual is None):return False
        reference_address=address(contextual)
    else:
        reference_address=address(ref.get('address_raw'))
    if set(changes)=={'reading'}:
        mapped=municipal_comparison_address(ref,facility,entry)
        if mapped is not None and address(mapped)==reference_address:return True
    sources=[facility.get('address')]
    detail=facility.get('address_source',{})
    if detail.get('url')==facility.get('native_source_id'):
        sources.append(detail.get('address_raw'))
    # A source may publish only a locality. Exact full street numbers, when
    # present, must match; do not accept lot 1 as a prefix of lot 10.
    for raw in sources:
        expected=address(raw)
        actual=reference_address
        if not expected or not actual:continue
        actual_county,actual_locality=county(actual)
        expected_county,expected_locality=county(expected)
        # Omission is permitted; explicitly different counties are not.
        if actual_county and expected_county and actual_county!=expected_county:continue
        actual,expected=actual_locality,expected_locality
        if actual==expected:return True
        if strict_registered_address:continue
        if _additional_aza_matches(actual,expected,ref,facility):return True
        suffix=actual[len(expected):] if actual.startswith(expected) else ''
        # Unit comparison can turn a locality word (五番領, 後三条町) into
        # digits. Keep the acquired locality's scope; the comparison must not
        # invent a parcel that was never printed in that agency row. A newly
        # converted terminal parcel number still cannot prefix another lot.
        original_locality=re.sub(r'^〒\d{3}-\d{4}','',_comparison(raw))
        if (not re.search(r'\d',original_locality) and not re.search(r'\d$',expected)
            and suffix and suffix[0].isdigit()):return True
    return False


def _official_reading_authority(correction,facility):
    proof=correction.get('official_site_binding')
    if proof is None:return None,[]
    if not isinstance(proof,dict):return None,['invalid official site binding']
    link=proof.get('agency_link');native=facility.get('official_site_url')
    if (not isinstance(link,dict) or not _url(native)
        or link.get('url')!=facility.get('listing_url') or link.get('name_raw')!=facility.get('name_raw')
        or link.get('address_raw')!=raw_address(facility) or link.get('href_raw')!=native
        or not _plain(link.get('locator')) or link['locator']!=facility.get('source_locator')
        or not _hash(link.get('page_hash')) or link['page_hash']!=facility.get('page_hash')
        or not _date(link.get('fetched_at'))):
        return None,['official site binding differs from the acquired agency name/address/link observation']
    return _redirect_authority(proof,native)


def _official_reading_reference(ref,authority,facility):
    return (isinstance(ref,dict) and ref.get('source_kind')=='official_shrine'
        and ref.get('name_raw')==facility.get('listed_name')
        and _reference_in_scope(authority,ref.get('url'))
        and urlsplit(ref['url']).query==urlsplit(authority).query
        and _hash(ref.get('page_hash')) and _date(ref.get('checked_at')) and _plain(ref.get('locator')))


def _linked_locality_reference(ref,correction,facility):
    """An observed agency link identifies its own site's more precise address.

    Permit a locality followed by a literal aza/parcel, or a single explicit
    aza marker with an otherwise identical full address. Neither case replaces
    an existing street number or authorizes another site's same-name facility.
    """
    authority,problems=_official_reading_authority(correction,facility)
    if (problems or not authority or set(correction.get('changes',{}))!={'reading'}
        or not _official_reading_reference(ref,authority,facility)):return False
    proof=ref.get('address_identity_proof');raw=raw_address(facility)
    if (not isinstance(proof,dict) or proof.get('kind') not in ('agency_linked_locality_with_aza','agency_linked_aza_marker')
        or proof.get('listing_address_raw')!=raw
        or proof.get('official_address_raw')!=ref.get('address_raw')):return False
    expected=_comparison(raw).removeprefix(facility.get('prefecture',''))
    actual=_comparison(ref.get('address_raw')).removeprefix(facility.get('prefecture',''))
    literal=(ref.get('name_raw') in ref.get('excerpt','')
        and bool(ref.get('address_raw')) and ref['address_raw'] in ref.get('excerpt',''))
    if proof['kind']=='agency_linked_aza_marker':
        # Only an explicit marker, not an added aza name or another parcel.
        marker=re.fullmatch(r'(.+[市区町村郡])字([^0-9]+)([0-9]+(?:-[0-9]+)*(?:番地|番|号)?)',actual)
        return (proof.get('added_marker_raw')=='字' and bool(marker)
            and ''.join(marker.groups())==expected and literal)
    if not expected or re.search(r'\d',expected) or not actual.startswith(expected):return False
    suffix=actual[len(expected):]
    return (bool(re.fullmatch(r'(?:小字|字)[\u3400-\u9fff々〆ヶぁ-ゖァ-ヺー]+[0-9]+(?:-[0-9]+)*(?:番地|番|号)?',suffix))
        and literal)


_KUMADE_BOOKLET = 'https://www.my-kagawa.jp/files/user/site/dd5996c1b191e7ca81631b1f5ab2e69fb5a1229e.pdf'


def _normalized_reference_reading(ref):
    """Remove only declared separators between literal kana in a full reading."""
    raw=ref.get('reading_raw','');steps=ref.get('reading_normalization')
    if steps is None:
        return normalize_reading(raw)
    if ref.get('reading_scope')=='full_name' and isinstance(raw,str):
        ruby_source = ref.get('source_kind') == 'official_shrine' or (
            ref.get('source_kind') == 'tourism_booklet_reference' and ref.get('url') == _KUMADE_BOOKLET
        )
        if (steps==['remove printed reading spaces'] and ruby_source
            and re.fullmatch(r'[ぁ-ゖァ-ヶゝゞー]+(?:[ \u3000]+[ぁ-ゖァ-ヶゝゞー]+)+',raw)):
            return normalize_reading(raw.replace(' ','').replace('\u3000',''))
        if (steps==['remove printed reading middle dots']
            and re.fullmatch(r'[ぁ-ゖァ-ヶゝゞー]+(?:・[ぁ-ゖァ-ヶゝゞー]+)+',raw)):
            return normalize_reading(raw.replace('・',''))
    raise ValueError('unsupported or nonmechanical reference reading normalization')


def _joined_official_reading(ref,correction,facility,entry):
    authority,problems=_official_reading_authority(correction,facility)
    changes=correction.get('changes',{})
    if (problems or not authority or set(changes)!={'reading'} or ref.get('address_raw')
        or not _official_reading_reference(ref,authority,facility)):return False
    return any(_official_reading_reference(r,authority,facility)
        and _reference_matches(r,facility,entry,changes) and isinstance(r.get('excerpt'),str)
        and r['name_raw'] in r['excerpt'] and r.get('address_raw') and r['address_raw'] in r['excerpt']
        for r in correction.get('references',[]))


# Inspected publications linking a full shrine reading to a specific site.
# Each distinct source keeps its actual name, address and reading fields.
_PUBLISHED_READING_PAIRS = {
    ('01', '珸瑶瑁金刀比羅神社', '根室市珸瑶瑁1丁目128番地'): (
        dict(url='https://www.nemuro-kotohira.com/%E6%A0%B9%E5%AE%A4%E3%81%AE%E7%A5%9E%E7%A4%BE/',
             source_kind='official_shrine', locator='珸瑤瑁金刀比羅神社の社名・全文かな・鎮座地',
             name_raw='珸瑤瑁金刀比羅神社', reading_raw='ごようまいことひらじんじゃ',
             address_raw='根室市珸瑤瑁1丁目128番地',
             excerpt='珸瑤瑁金刀比羅神社 ／ ごようまいことひらじんじゃ ／ 根室市珸瑤瑁1丁目128番地'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=7460405000071',
             source_kind='government_corporate_register', locator='最新情報の商号・主たる事務所の所在地',
             name_raw='珸瑤瑁金刀比羅神社', address_raw='北海道根室市珸瑤瑁１丁目１２８番地',
             excerpt='珸瑤瑁金刀比羅神社 ／ 北海道根室市珸瑤瑁１丁目１２８番地'),
    ),
    ('25', '天御中主命神社', '近江八幡市大字中之庄612番地'): (
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode:view=1&view:oid=279',
             source_kind='official_agency', locator='詳細279の名称見出し・全文カナ・鎮座地',
             name_raw='天御中主命神社', reading_raw='アメノミナカヌシノミコトジンジャ',
             address_raw='滋賀県近江八幡市大字中之庄612番地612',
             excerpt='天御中主命神社 ／ アメノミナカヌシノミコトジンジャ ／ 滋賀県近江八幡市大字中之庄612番地612'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=1160005007164',
             source_kind='government_corporate_register', locator='最新情報の商号・フリガナ・主たる事務所の所在地',
             name_raw='天御中主命神社', reading_raw='アメノミナカヌシノミコトジンジャ',
             address_raw='滋賀県近江八幡市中之庄町６１２番地',
             excerpt='天御中主命神社 ／ アメノミナカヌシノミコトジンジャ ／ 滋賀県近江八幡市中之庄町６１２番地'),
    ),
    ('26', '京都大神宮', '京都市下京区寺町通四条下ル貞安前ノ町622'): (
        dict(url='https://powerspot-jinja.jp/kyoto-daijingu/', source_kind='independent_site_visit',
             locator='記事の社名、歴史の読み方、アクセスの住所', name_raw='京都大神宮',
             reading_raw='きょうとだいじんぐう', address_raw='京都府京都市下京区寺町通四条下る貞安前之町622番',
             excerpt='京都大神宮 ／ きょうとだいじんぐう ／ 京都府京都市下京区寺町通四条下る貞安前之町622番'),
        dict(url='https://kyotodaijingu.jp/', source_kind='official_shrine',
             locator='トップページの名称とお問い合わせの所在地', name_raw='京都大神宮',
             address_raw='京都府京都市下京区寺町通四条下る貞安前之町622番',
             excerpt='京都大神宮 ／ 京都府京都市下京区寺町通四条下る貞安前之町622番'),
    ),
    ('23', '尾張大國靈神社', '愛知県稲沢市国府宮1丁目1番1号'): (
        dict(url='https://aichinavi.jp/member/%E5%B0%BE%E5%BC%B5%E5%A4%A7%E5%9C%8B%E9%9C%8A%E7%A5%9E%E7%A4%BE',
             source_kind='association_reference', locator='会員紹介の名称・全文かなと基本情報の所在地',
             name_raw='尾張大國霊神社', reading_raw='おわりおおくにたまじんじゃ',
             address_raw='愛知県 稲沢市 国府宮1-1-1',
             excerpt='尾張大國霊神社 ／ おわりおおくにたまじんじゃ ／ 愛知県 稲沢市 国府宮1-1-1'),
        dict(url='https://www.konomiya.or.jp/access', source_kind='official_shrine',
             locator='アクセスの社名と所在地', name_raw='尾張大國霊神社',
             address_raw='愛知県稲沢市国府宮１丁目１番１号',
             excerpt='尾張大國霊神社（国府宮） ／ 愛知県稲沢市国府宮１丁目１番１号'),
    ),
    ('26', '御靈神社', '京都市西京区桂久方町47-1'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=4130005001547',
             source_kind='government_corporate_register', locator='最新情報の商号・フリガナ・主たる事務所の所在地',
             name_raw='御霊神社', reading_raw='ゴリョウジンジャ', address_raw='京都府京都市西京区桂久方町４７番地ノ１',
             excerpt='御霊神社 ／ ゴリョウジンジャ ／ 京都府京都市西京区桂久方町４７番地ノ１'),
        dict(url='https://id.ndl.go.jp/auth/ndlna/01237172', source_kind='national_library_authority',
             locator='名称/タイトル・別名/別タイトル・出典', name_raw='御霊神社 (京都市)',
             excerpt='御霊神社 (京都市) ／ 下桂御霊神社 (シモカツラ ゴリョウ ジンジャ) ／ 下桂御靈神社誌'),
        dict(url='https://ja.kyoto.travel/tourism/single01.php?category_id=7&tourism_id=543',
             source_kind='municipal_reference', locator='基本情報の正式名称・よみがな・住所所在地',
             name_raw='下桂御霊神社', address_raw='京都市西京区桂久方町47-1',
             excerpt='下桂御霊神社 ／ しもかつらごりょうじんじゃ ／ 京都市西京区桂久方町47-1'),
    ),
    ('26', '日吉神社', '京都市右京区京北矢代中町宮ケ谷54'): (
        dict(url='https://kyoto-keihoku.jp/howto/see/1673/', source_kind='regional_editorial_reference',
             locator='矢代の施設情報の名称・全文かな・所在地', name_raw='日吉神社',
             reading_raw='ひよしじんじゃ', address_raw='京都市右京区京北矢代中町宮ヶ谷54番地',
             excerpt='日吉神社（ひよしじんじゃ） ／ 京都市右京区京北矢代中町宮ヶ谷54番地'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=8130005005791',
             source_kind='government_corporate_register', locator='最新情報の商号・主たる事務所の所在地',
             name_raw='日吉神社', address_raw='京都府京都市右京区京北矢代中町宮ケ谷５４番地',
             excerpt='日吉神社 ／ 京都府京都市右京区京北矢代中町宮ケ谷５４番地'),
        dict(url='https://jmapps.ne.jp/kyotocity_bunka/det.html?data_id=551', source_kind='municipal_reference',
             locator='市指天24の所有者・所在地・説明文', name_raw='日吉神社',
             excerpt='日吉神社 ／ 右京区 ／ 矢代の日吉神社の裏山'),
    ),
    ('18', '神明神社', '福井県あわら市東山３９－４'): (
        dict(url='https://www.city.awara.lg.jp/gikai/gikaidayori/gikaidayori55_d/fil/001.pdf',
             source_kind='municipal_council_bulletin', locator='PDF1頁右・冊子16頁「東山の阿弥陀如来坐像」第1行のルビ',
             name_raw='神明神社', address_raw='あわら市東山', reading_raw='しんめいじんじゃ',
             excerpt='あわら市東山神明神社拝殿 ／ しんめいじんじゃ'),
        dict(url='https://www.city.awara.lg.jp/mokuteki/education/kyoudo/kyoudorekishishiryo/awarashinobunkazai/sisitei/tyoukoku/p006136.html',
             source_kind='municipal_cultural_property', locator='概説「東山区の神明神社境内」と概要の所在地欄',
             name_raw='神明神社', address_raw='福井県あわら市東山39字4番',
             excerpt='阿弥陀如来坐像 ／ 福井県あわら市東山39字4番（神明神社）'),
        dict(url='https://www.jinja-fukui.jp/detail/index.php?ID=20161212_144243',
             source_kind='official_agency', locator='神社名・鎮座地の表', name_raw='神明神社',
             address_raw='福井県あわら市東山３９－４', excerpt='神明神社 ／ 福井県あわら市東山３９－４'),
    ),
    ('26', '天満宮', '京都市伏見区淀生津町一丁道1'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=2130005001607',
             source_kind='government_corporate_register', locator='最新情報の商号・フリガナ・主たる事務所の所在地',
             name_raw='天満宮', reading_raw='テンマングウ', address_raw='京都府京都市伏見区淀生津町３５６番地',
             excerpt='天満宮 ／ テンマングウ ／ 京都府京都市伏見区淀生津町３５６番地'),
        dict(url='http://www.kyoto-jinjacho.or.jp/shrine/09.html', source_kind='official_agency',
             locator='tr global occurrence=32; four direct td.gr12/td.shlist name/postal/address/phone',
             name_raw='天満宮', address_raw='京都市伏見区淀生津町一丁道1', excerpt='天満宮 ／ 京都市伏見区淀生津町一丁道1'),
        dict(url='https://www.city.kyoto.lg.jp/kensetu/page/0000022469.html', source_kind='municipal_tree_inventory',
             locator='エリアFのF06と区民の誇りの木の地図', name_raw='天満宮',
             excerpt='F06　天満宮（淀生津）　クスノキ'),
        dict(url='https://data.city.kyoto.lg.jp/resource/?id=20504', source_kind='municipal_parcel_map',
             locator='町名一覧4473行と地番図レコード615048', name_raw='伏見区淀生津町',
             address_raw='356-1', excerpt='伏見区淀生津町 ／ 356-1'),
        dict(url='https://api.openstreetmap.org/api/0.6/map?bbox=135.72230,34.88245,135.72300,34.88305',
             source_kind='community_map_observation', locator='天満宮の点9687821364と拝殿・本殿1232837704・1232837705',
             name_raw='天満宮', excerpt='天満宮 ／ 拝殿 ／ 本殿'),
    ),
    ('26', '幸神社', '京都市上京区寺町通今出川上ル西入ル幸神町303'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=1130005001558',
             source_kind='government_corporate_register', locator='最新情報の商号・フリガナ・主たる事務所の所在地',
             name_raw='幸神社', reading_raw='サイノカミノヤシロ', address_raw='京都府京都市上京区寺町通今出川上る西入幸神町３０３番地',
             excerpt='幸神社 ／ サイノカミノヤシロ ／ 京都府京都市上京区寺町通今出川上る西入幸神町３０３番地'),
        dict(url='https://www.city.kyoto.lg.jp/kotsu/cmsfiles/contents/0000113/113828/2011.10.pdf',
             source_kind='municipal_tourism_booklet', locator='PDF2頁 幸神社の見出しと寺町通・今出川通の案内図',
             name_raw='幸神社', reading_raw='さいのかみのやしろ', excerpt='幸神社 〔さいのかみのやしろ〕'),
    ),
    ('26', '大將軍神社', '京都市北区西賀茂角社町129'): (
        dict(url='https://www.buccyake-kojiki.com/archives/1062793679.html', source_kind='independent_field_article',
             locator='本文冒頭の社名・全文かなと住所欄', name_raw='大将軍神社', reading_raw='たいしょうぐんじんじゃ',
             address_raw='京都府京都市北区西賀茂角社町129', excerpt='大将軍神社（たいしょうぐんじんじゃ） ／ 京都府京都市北区西賀茂角社町129'),
        dict(url='https://www.city.kyoto.lg.jp/shobo/cmsfiles/contents/0000081/81474/2bunkazai.pdf',
             source_kind='municipal_heritage_inventory', locator='PDF1頁 ID 1102525の対象物と所在地',
             name_raw='大将軍神社', address_raw='北区西賀茂角社町１２９番地',
             excerpt='大将軍神社 ／ 北区西賀茂角社町１２９番地'),
        dict(url='https://www2.city.kyoto.lg.jp/bunshi/bunkazai/siteisyasinn/kannsetumei.html',
             source_kind='municipal_heritage_site', locator='大将軍神社文化財環境保全地区の見出しと読み欄',
             name_raw='大将軍神社文化財環境保全地区',
             excerpt='大将軍神社文化財環境保全地区 ／ たいしょうぐんじんじゃぶんかざいかんきょうほぜんちく'),
    ),
    ('26', '文子天満宮神社', '京都市下京区間ノ町通花屋町下ル天神町400'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=7130005001635',
             source_kind='government_corporate_register', locator='最新情報の商号・フリガナ・主たる事務所の所在地',
             name_raw='文子天満宮神社', reading_raw='アヤコテンマングウジンジャ',
             address_raw='京都府京都市下京区間之町通花屋町下る天神町４００番地',
             excerpt='文子天満宮神社 ／ アヤコテンマングウジンジャ ／ 京都府京都市下京区間之町通花屋町下る天神町４００番地'),
        dict(url='https://www2.city.kyoto.lg.jp/somu/bunsyo/kouhou/r0603/0329/0329_94.pdf',
             source_kind='municipal_gazette', locator='PDF1頁 建造物の名称及び所在地の文子天満宮神社の欄',
             name_raw='文子天満宮神社', address_raw='京都市下京区間之町通花屋町下る天神町４００番地',
             excerpt='文子天満宮神社 ／ 京都市下京区間之町通花屋町下る天神町４００番地'),
    ),
    ('26', '白峯神宮', '京都市上京区今出川通堀川東入飛鳥井町261'): (
        dict(url='https://www.city.kyoto.lg.jp/kamigyo/cmsfiles/contents/0000012/12734/01_spot.pdf',
             source_kind='municipal_tourism_booklet', locator='PDF2頁 白峯神宮の見出しと今出川通堀川東入の案内',
             name_raw='白峯神宮', reading_raw='しらみねじんぐう', address_raw='今出川通堀川東入',
             excerpt='白峯神宮 しらみねじんぐう ／ 今出川通堀川東入'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=9130005001575',
             source_kind='government_corporate_register', locator='最新情報の商号と主たる事務所の所在地',
             name_raw='白峯神宮', address_raw='京都府京都市上京区今出川通堀川東入飛鳥井町２６１番地',
             excerpt='白峯神宮 ／ 京都府京都市上京区今出川通堀川東入飛鳥井町２６１番地'),
        dict(url='https://geoshape.ex.nii.ac.jp/nrct-poi/resource/27/270000216800.html',
             source_kind='historical_gazetteer', locator='基本情報の名称・名称（よみ）・住所',
             name_raw='白峯神宮', reading_raw='しらみねじんぐう', address_raw='京都府 京都市 上京区飛鳥井町261番地',
             excerpt='白峯神宮 ／ しらみねじんぐう ／ 京都府 京都市 上京区飛鳥井町261番地'),
    ),
    ('41', '妙見神社', '唐津市藤崎通り７０２２'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=7300005005148', source_kind='government_corporate_register',
             locator='div.corpInfo 最新情報 法人番号・商号又は名称・フリガナ・本店又は主たる事務所の所在地', name_raw='妙見神社',
             address_raw='佐賀県唐津市藤崎通７０２２番地', reading_raw='ミョウケンジンジャ',
             excerpt='妙見神社 ／ ミョウケンジンジャ ／ 佐賀県唐津市藤崎通７０２２番地'),
        dict(url='https://saga-jinjacho.jp/%E5%A6%99%E8%A6%8B%E7%A5%9E%E7%A4%BE/', source_kind='official_agency',
             locator='社名見出し・鎮座地', name_raw='妙見神社', address_raw='唐津市藤崎通り７０２２', excerpt='妙見神社 ／ 唐津市藤崎通り７０２２'),
        dict(url='https://myoukenjinja.jp/access/', source_kind='official_shrine_location_reference',
             locator='アクセス／所在地・バスの場合', name_raw='妙見神社', address_raw='佐賀県唐津市藤崎通7022',
             excerpt='妙見神社 ／ 佐賀県唐津市藤崎通7022'),
        dict(url='https://www1.g-reiki.net/karatsu/reiki_honbun/r079RG00000003.html', source_kind='municipal_locality_notice',
             locator='昭和22年5月3日 唐津市告示第12号、藤崎の行', name_raw='藤崎通', excerpt='藤崎通 ／ ふじさきどおり'),
    ),
    ('41', '佐嘉神社', '佐賀市松原町２－１０－４３'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=8300005000602', source_kind='government_corporate_register',
             locator='div.corpInfo 最新情報 法人番号・商号又は名称・フリガナ・本店又は主たる事務所の所在地', name_raw='佐嘉神社',
             address_raw='佐賀県佐賀市松原２丁目１０番４３号', reading_raw='サガジンジャ',
             excerpt='佐嘉神社 ／ サガジンジャ ／ 佐賀県佐賀市松原２丁目１０番４３号'),
        dict(url='https://saga-jinjacho.jp/%E4%BD%90%E5%98%89%E7%A5%9E%E7%A4%BE/', source_kind='official_agency',
             locator='社名見出し・鎮座地', name_raw='佐嘉神社', address_raw='佐賀市松原町２－１０－４３', excerpt='佐嘉神社 ／ 佐賀市松原町２－１０－４３'),
        dict(url='https://sagajinjya.jp/access/', source_kind='official_shrine_location_reference',
             locator='交通のご案内／所在地・佐賀駅からの経路', name_raw='佐嘉神社', address_raw='佐賀県佐賀市松原2-10-43',
             excerpt='佐嘉神社 ／ 佐賀県佐賀市松原2-10-43'),
        dict(url='https://www.city.saga.lg.jp/sangyo-machizukuri/toshi-kotsu/4/5/2/2461.html', source_kind='municipal_heritage_location',
             locator='都市景観重要建築物等、所在地と説明文', name_raw='佐嘉、松原神社のクスノキ群', address_raw='佐賀市松原2-10-43',
             excerpt='佐嘉、松原神社のクスノキ群 ／ 佐賀市松原2-10-43'),
    ),
    ('41', '仁比山神社', '神埼郡神埼町的１６９２'): (
        dict(url='https://www.city.kanzaki.saga.jp/site_files/file/2019/201903/p1d6ap9c3o12rpdvkauc1vrru594.pdf', source_kind='municipal_regional_guide',
             locator='PDF第5頁、印字4、ふるさと名物（3）右側写真下に社名とルビ', name_raw='仁比山神社', address_raw='',
             reading_raw='にいやまじんじゃ', excerpt='仁比山神社 ／ にいやまじんじゃ'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=4300005002065', source_kind='government_corporate_register',
             locator='div.corpInfo 最新情報 法人番号・商号又は名称・フリガナ・本店又は主たる事務所の所在地', name_raw='仁比山神社',
             address_raw='佐賀県神埼市神埼町的１６９２番地', reading_raw='', excerpt='仁比山神社 ／ 佐賀県神埼市神埼町的１６９２番地'),
        dict(url='https://saga-jinjacho.jp/%E4%BB%81%E6%AF%94%E5%B1%B1%E7%A5%9E%E7%A4%BE/', source_kind='official_agency',
             locator='社名見出し・鎮座地', name_raw='仁比山神社', address_raw='神埼郡神埼町的１６９２', excerpt='仁比山神社 ／ 神埼郡神埼町的１６９２'),
        dict(url='https://www.pref.saga.lg.jp/kiji00310146/3_10146_63_1803201-12731.pdf', source_kind='municipal_merger_notice',
             locator='平成18年3月20日号、神埼市の町・字の区域・名称 新旧表', name_raw='的', excerpt='大字的 ／ 的'),
    ),
    ('26', '建勲神社', '京都市北区紫野北船岡町49'): (
        dict(url='https://kenkun-jinja.org/', source_kind='official_shrine_reading_reference',
             locator='冒頭・正式な読みと通称を記す段落', name_raw='建勲神社', reading_raw='たけいさおじんじゃ',
             excerpt='建勲神社 ／ 正式には「たけいさおじんじゃ」'),
        dict(url='https://www.city.kyoto.lg.jp/tokei/cmsfiles/contents/0000339/339942/23_daitokuzi.pdf', source_kind='municipal_reference',
             locator='PDF第9頁・歴史的資産「建勲神社」', name_raw='建勲神社', address_raw='北区紫野北船岡町',
             excerpt='建勲神社 ／ 北区紫野北船岡町 ／ 正しくは「たけいさおじんじゃ」'),
        dict(url='https://kunishitei.bunka.go.jp/heritage/detail/101/00007058', source_kind='government_heritage_catalog',
             locator='名称・所在地・所有者名欄', name_raw='建勲神社本殿', address_raw='京都府京都市北区紫野北舟岡町49',
             excerpt='建勲神社本殿 ／ 京都府京都市北区紫野北舟岡町49 ／ 宗教法人建勲神社'),
        dict(url='http://www.kyoto-jinjacho.or.jp/shrine/03.html', source_kind='official_agency',
             locator='tr global occurrence=28; four direct td.gr12/td.shlist name/postal/address/phone',
             name_raw='建勲神社', address_raw='京都市北区紫野北船岡町49', excerpt='建勲神社 ／ 京都市北区紫野北船岡町49'),
    ),
    ('26', '晴明神社', '京都市上京区堀川通一条上ル晴明町806-1'): (
        dict(url='https://www.city.kyoto.lg.jp/kotsu/cmsfiles/contents/0000297/297233/off_202111_s.pdf', source_kind='municipal_tourism_booklet',
             locator='PDF第2頁・晴明神社の見出しにある全文かな', name_raw='晴明神社', reading_raw='せいめいじんじゃ',
             excerpt='晴明神社 ／ せいめいじんじゃ'),
        dict(url='https://www.city.kyoto.lg.jp/templates/shingikai_kekka/cmsfiles/contents/0000217/217546/2802ref04.pdf', source_kind='municipal_site_index',
             locator='PDF第4頁・通しNo.88の神社名・行政区・所在地欄', name_raw='晴明神社', address_raw='葭屋町通一条上る晴明町806-1',
             excerpt='晴明神社 ／ 上京区 ／ 葭屋町通一条上る晴明町806-1'),
        dict(url='https://www.city.kyoto.lg.jp/kamigyo/cmsfiles/contents/0000083/83714/sisekibunnka46.pdf', source_kind='municipal_history_reference',
             locator='PDF第6頁・印刷6頁「晴明神社」', name_raw='晴明神社', excerpt='晴明神社 ／ 今では堀川通に面していますが、元は葭屋町通が表口でした'),
        dict(url='https://www.seimeijinja.jp/access/', source_kind='official_shrine_location_reference',
             locator='所在地と市バス案内', name_raw='晴明神社', address_raw='京都市上京区晴明町806（堀川通一条上ル）',
             excerpt='晴明神社 ／ 京都市上京区晴明町806（堀川通一条上ル）'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=5130005001587', source_kind='government_corporate_profile',
             locator='法人番号5130005001587の名称・本店又は主たる事務所の所在地', name_raw='晴明神社',
             address_raw='京都府京都市上京区葭屋町通一条上る晴明町８０６番地の１', excerpt='晴明神社 ／ 京都府京都市上京区葭屋町通一条上る晴明町８０６番地の１'),
        dict(url='http://www.kyoto-jinjacho.or.jp/shrine/02.html', source_kind='official_agency',
             locator='tr global occurrence=23; four direct td.gr12/td.shlist name/postal/address/phone',
             name_raw='晴明神社', address_raw='京都市上京区堀川通一条上ル晴明町806-1', excerpt='晴明神社 ／ 京都市上京区堀川通一条上ル晴明町806-1'),
    ),
    ('25', '熊野神社', '蒲生郡日野町熊野'): (
        dict(url='https://data.bodik.jp/dataset/e3f3ad12-171c-442b-95b5-896f4b50e5a7/resource/e431dddb-dc3a-4699-b570-9d77043306fa/download/gtfs20260401.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 51行 ja-Hrkt、対応するstops.txt 49行', name_raw='熊野神社', reading_raw='くまのじんじゃ',
             excerpt='stop_name=熊野神社 ／ record_id=52_01 ／ translation=くまのじんじゃ'),
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode%3Aview=1&view%3Aoid=749', source_kind='official_agency',
             locator='神社名・鎮座地欄', name_raw='熊野神社', address_raw='滋賀県蒲生郡日野町熊野215', reading_raw='クマノ',
             excerpt='熊野神社（クマノ） ／ 滋賀県蒲生郡日野町熊野215'),
        dict(url='https://www.town.shiga-hino.lg.jp/cmsfiles/contents/0000004/4860/jikokuR8.4.1.pdf', source_kind='municipal_transit_map',
             locator='PDF第1頁、平子・西明寺線の始発停留所名', name_raw='熊野神社', excerpt='平子・西明寺線 ／ 熊野神社'),
        dict(url='https://geoshape.ex.nii.ac.jp/ka/topojson/2020/25/r2ka25383.topojson', source_kind='census_town_geometry',
             locator='令和2年町丁・字等別境界の地物属性', name_raw='大字熊野', excerpt='KEY_CODE=253830330 ／ S_NAME=大字熊野'),
    ),
    ('25', '治田神社', '草津市南笠町'): (
        dict(url='https://data.bodik.jp/dataset/e3f3ad12-171c-442b-95b5-896f4b50e5a7/resource/e4ea2950-0943-4591-93d7-2dbaf78fc9dc/download/gtfsjp__260301.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 39行 ja-Hrkt、対応するstops.txt 37行', name_raw='治田神社', reading_raw='はるたじんじゃ',
             excerpt='stop_name=治田神社 ／ record_id=1450_02 ／ translation=はるたじんじゃ'),
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode%3Aview=1&view%3Aoid=346', source_kind='official_agency',
             locator='神社名・鎮座地欄', name_raw='治田神社', address_raw='滋賀県草津市南笠町925', reading_raw='ハルタ',
             excerpt='治田神社（ハルタ） ／ 滋賀県草津市南笠町925'),
        dict(url='https://www.shiga-bunkazai.jp/shigabun-shinbun/best-place-in-shiga/meisyozue381/', source_kind='prefectural_research_site_visit',
             locator='冒頭の鎮座地と末尾のまめバス案内', name_raw='治田神社', address_raw='草津市南笠町', excerpt='草津市南笠町治田神社 ／ 治田神社前'),
        dict(url='https://geoshape.ex.nii.ac.jp/ka/topojson/2020/25/r2ka25206.topojson', source_kind='census_town_geometry',
             locator='令和2年町丁・字等別境界の地物属性', name_raw='南笠町', excerpt='KEY_CODE=252060443 ／ S_NAME=南笠町'),
    ),
    ('25', '椿神社', '甲賀市甲賀町隠岐'): (
        dict(url='https://data.bodik.jp/dataset/e3f3ad12-171c-442b-95b5-896f4b50e5a7/resource/1748c826-cdb3-4e42-af85-6b8781a4aaff/download/r8.4.1gtfs.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 264行 ja-Hrkt、対応するstops.txt 197行', name_raw='椿神社', reading_raw='つばきじんじゃ',
             excerpt='field_value=椿神社 ／ translation=つばきじんじゃ'),
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode%3Aview=1&view%3Aoid=605', source_kind='official_agency',
             locator='神社名・鎮座地欄', name_raw='椿神社', address_raw='滋賀県甲賀市甲賀町隠岐2075', reading_raw='ツバキ',
             excerpt='椿神社（ツバキ） ／ 滋賀県甲賀市甲賀町隠岐2075'),
        dict(url='https://www.city.koka.lg.jp/secure/25290/13sayama.pdf', source_kind='municipal_reference',
             locator='PDF第11頁 表5-3項目35、名称と住所欄', name_raw='椿神社の流鏑馬神事', address_raw='甲賀市甲賀町隠岐2075番地',
             excerpt='椿神社の流鏑馬神事 ／ 甲賀市甲賀町隠岐2075番地'),
        dict(url='https://geoshape.ex.nii.ac.jp/ka/topojson/2020/25/r2ka25209.topojson', source_kind='census_town_geometry',
             locator='令和2年町丁・字等別境界の地物属性', name_raw='隠岐', excerpt='KEY_CODE=252091050 ／ S_NAME=隠岐'),
    ),
    ('25', '熊野神社', '甲賀市土山町山中'): (
        dict(url='https://data.bodik.jp/dataset/e3f3ad12-171c-442b-95b5-896f4b50e5a7/resource/1748c826-cdb3-4e42-af85-6b8781a4aaff/download/r8.4.1gtfs.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 562行 ja-Hrkt、対応するstops.txt 378行', name_raw='熊野神社',
             reading_raw='くまのじんじゃ', excerpt='field_value=熊野神社 ／ translation=くまのじんじゃ'),
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode%3Aview=1&view%3Aoid=585', source_kind='official_agency',
             locator='神社名・鎮座地欄', name_raw='熊野神社', address_raw='滋賀県甲賀市土山町山中194', reading_raw='クマノ',
             excerpt='熊野神社（クマノ） ／ 滋賀県甲賀市土山町山中194'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=7160005002812', source_kind='government_corporate_profile',
             locator='最新情報の商号又は名称と本店又は主たる事務所の所在地', name_raw='熊野神社', address_raw='滋賀県甲賀市土山町山中第１９４番地',
             excerpt='熊野神社 ／ 滋賀県甲賀市土山町山中第１９４番地'),
        dict(url='https://geoshape.ex.nii.ac.jp/ka/topojson/2020/25/r2ka25209.topojson', source_kind='census_town_geometry',
             locator='令和2年町丁・字等別境界の地物属性', name_raw='山中', excerpt='KEY_CODE=252090710 ／ S_NAME=山中'),
    ),
    ('19', '天狗社', '南都留郡忍野村内野381-1'): (
        dict(url='https://gtfs-jp.buskita.com/fjb/gtfs.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 1775行 ja-Hrkt、対応するstops.txt 899行', name_raw='天狗社', reading_raw='てんぐしゃ',
             excerpt='field_value=天狗社 ／ translation=てんぐしゃ'),
        dict(url='https://www.yamanashi-jinjacho.or.jp/intro/search/detail/7131', source_kind='official_agency',
             locator='神社名・コードNo.・鎮座地欄', name_raw='天狗社', address_raw='南都留郡忍野村内野381-1', reading_raw='',
             excerpt='天狗社 ／ 南都留郡忍野村内野381-1'),
        dict(url='https://www.vill.oshino.lg.jp/page/1125.html', source_kind='municipal_reference',
             locator='見出し・本文中の天狗社・住所欄', name_raw='天狗社', address_raw='山梨県南都留郡忍野村内野381-1', reading_raw='',
             excerpt='内野天狗社 ／ 山梨県南都留郡忍野村内野381-1'),
        dict(url='https://www.yamanashi-kankou.jp/kankou/spot/p1_4301.html', source_kind='regional_tourism_context',
             locator='基本情報の住所とアクセス欄、忍野村役場観光産業課の問合せ先。', name_raw='天狗社', address_raw='南都留郡\u3000忍野村内野',
             reading_raw='', excerpt='バス停「天狗社」'),
    ),
    ('19', '神明社', '上野原市鶴島961'): (
        dict(url='https://gtfs-jp.buskita.com/fjb/gtfs.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 1474行 ja-Hrkt、対応するstops.txt 501行', name_raw='神明社', reading_raw='しんめいしゃ',
             excerpt='field_value=神明社前 ／ translation=しんめいしゃ'),
        dict(url='https://www.yamanashi-jinjacho.or.jp/intro/search/detail/8086', source_kind='official_agency',
             locator='神社名・コードNo.・鎮座地欄', name_raw='神明社', address_raw='上野原市鶴島961', reading_raw='',
             excerpt='神明社 ／ 上野原市鶴島961'),
        dict(url='https://www.city.uenohara.yamanashi.jp/uploaded/attachment/6669.pdf', source_kind='municipal_reference',
             locator='PDF4頁の印刷7頁左下、島田・巌地区「会場」欄から鶴島（神明社前）', name_raw='神明社', address_raw='鶴島', reading_raw='',
             excerpt='鶴島（神明社前）'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=9090005003106', source_kind='corporate_profile_current',
             locator='最新情報の名称・所在地欄', name_raw='神明社', address_raw='山梨県上野原市鶴島９６１番地', reading_raw='',
             excerpt='神明社 ／ 山梨県上野原市鶴島９６１番地'),
    ),
    ('02', '諏訪神社', '青森市栄町一丁目'): (
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=7420005000797', source_kind='government_corporate_register',
             locator='最新情報・法人番号・商号又は名称・フリガナ・本店又は主たる事務所の所在地', name_raw='諏訪神社', address_raw='青森県青森市栄町１丁目４番２６号',
             reading_raw='スワジンジャ', excerpt='諏訪神社 ／ スワジンジャ ／ 青森県青森市栄町１丁目４番２６号'),
        dict(url='http://www.aomori-jinjacho.or.jp/jinja/sub_1a.html', source_kind='agency',
             locator='#list_1 tr[27]', name_raw='諏訪神社', address_raw='青森市栄町一丁目', excerpt='諏訪神社 ／ 青森市栄町一丁目'),
        dict(url='https://www.city.aomori.aomori.jp/_res/projects/default_project/_page_/001/005/289/r8yoimiyajoho.pdf', source_kind='municipal_festival_schedule',
             locator='PDF1頁 7月24日及び7月26日の神社名・住所欄（令和8年5月26日現在）', name_raw='諏訪神社', address_raw='栄町1-4-26',
             excerpt='諏訪神社 ／ 栄町1-4-26'),
        dict(url='https://www.aomori-suwajinja.org/access1.html', source_kind='official_shrine_location_reference',
             locator='アクセスの社名・所在地', name_raw='諏訪神社', address_raw='〒030-0903\u3000青森県青森市栄町１丁目４番２６号',
             excerpt='諏訪神社 ／ 〒030-0903\u3000青森県青森市栄町１丁目４番２６号'),
    ),
    ('37', '八幡神社', '三豊市仁尾町大字仁尾乙1847番地1'): (
        dict(url='https://www.city.mitoyo.lg.jp/material/files/group/16/canb_rubi.pdf', source_kind='municipal_reference',
             locator='PDF第31頁・印刷30頁の指定避難場所一覧 No.59 日本語社名の二つのルビ・所在地欄', name_raw='八幡神社',
             address_raw='仁尾町仁尾乙47-1', reading_raw='はちまんじんじゃ', excerpt='八幡神社 ／ はちまんじんじゃ ／ 仁尾町仁尾乙47-1'),
        dict(url='https://www.city.mitoyo.lg.jp/kakuka/seisaku/sangyo/14_1/4/2504.html', source_kind='municipal_reference',
             locator='施設紹介本文の「場所」行', name_raw='履脱八幡神社', address_raw='三豊市仁尾町仁尾乙1847-1',
             reading_raw='くつぬぎはちまんじんじゃ', excerpt='履脱八幡神社 ／ 三豊市仁尾町仁尾乙1847-1'),
        dict(url='https://www.city.mitoyo.lg.jp/kakuka/seisaku/sangyo/14_1/4/2504.html', source_kind='municipal_reference',
             locator='同じページの「地図情報の詳細」、表caption・住所行', name_raw='履脱八幡神社', address_raw='香川県三豊市仁尾町仁尾乙47-1',
             excerpt='履脱八幡神社 ／ 香川県三豊市仁尾町仁尾乙47-1'),
        dict(url='https://kagawakenjinjacho.or.jp/shrine/%E5%85%AB%E5%B9%A1%E7%A5%9E%E7%A4%BE-45/', source_kind='official_agency',
             locator='個別ページの社名と鎮座地', name_raw='八幡神社', address_raw='三豊市仁尾町大字仁尾乙1847番地1',
             excerpt='八幡神社 ／ 三豊市仁尾町大字仁尾乙1847番地1'),
    ),
    ('19', '鼓楽神社', '上野原市四方津1896'): (
        dict(url='https://gtfs-jp.buskita.com/fjb/gtfs.zip', source_kind='transit_operator_gtfs',
             locator='translations.txt 1495行 ja-Hrkt、対応するstops.txt 533行',
             name_raw='鼓楽神社', reading_raw='こらくじんじゃ',
             excerpt='field_value=鼓楽神社前 ／ translation=こらくじんじゃ'),
        dict(url='https://www.yamanashi-jinjacho.or.jp/intro/search/detail/8075', source_kind='official_agency',
             locator='神社名・コードNo.・鎮座地欄', name_raw='鼓楽神社',
             address_raw='上野原市四方津1896', excerpt='鼓楽神社 ／ 上野原市四方津1896'),
        dict(url='https://www.city.uenohara.yamanashi.jp/site/kyoiku/1581.html', source_kind='municipal_reference',
             locator='見出し・所在地欄', name_raw='鼓楽神社',
             address_raw='上野原市四方津1896', excerpt='鼓楽神社のウラジロガシ ／ 上野原市四方津1896'),
    ),
    ('20', '牛牧神社', '下伊那郡高森町大字牛牧2104'): (
        dict(url='https://kaisei-jp.net/ooshika/%E5%9C%B0%E8%B3%AA%E5%AD%A6/%E4%B8%8B%E4%BC%8A%E9%82%A3%E5%8C%97%E9%83%A8%E3%81%AE%E5%9C%B0%E5%BD%A2%E3%82%92%E8%A6%B3%E5%AF%9F/',
             source_kind='regional_field_observation', locator='断層地形解説の社名全文かなと写真見出し',
             name_raw='牛牧神社', reading_raw='うしまきじんじゃ', address_raw='高森町牛牧',
             excerpt='牛牧神社（うしまきじんじゃ） ／ 牛牧神社（高森町牛牧）'),
        dict(url='https://www.nagano-jinjacho.jp/shibu/hani.htm', source_kind='official_agency',
             locator='飯伊支部・牛牧神社の一覧行', name_raw='牛牧神社',
             address_raw='下伊那郡高森町大字牛牧2104', excerpt='牛牧神社 ／ 下伊那郡高森町大字牛牧2104'),
        dict(url='https://www.town.nagano-takamori.lg.jp/docs/12697.html', source_kind='municipal_reference',
             locator='牛牧獅子舞・祭りを行っている場所と牛牧神社の見出し', name_raw='牛牧神社',
             address_raw='高森町牛牧地区', excerpt='高森町牛牧地区の牛牧神社'),
    ),
    ('25', '山王神社', '東近江市建部北町'): (
        dict(url='https://repository.nabunken.go.jp/dspace/bitstream/11177/2472/1/CaoNews90.pdf',
             source_kind='national_research_publication',
             locator='PDF第55頁・印刷54頁の山王神社周辺見出しとルビと所在地',
             name_raw='山王神社周辺', reading_raw='さんのうじんじゃ', address_raw='滋賀県八日市市建部北町',
             excerpt='山王神社周辺／さんのうじんじゃ／滋賀県八日市市建部北町'),
        dict(url='https://www.shiga-jinjacho.jp/ycBBS/Board.cgi/02_jinja_db/db/ycDB_02jinja-pc-detail.html?mode%3Aview=1&view%3Aoid=431',
             source_kind='official_agency', locator='.j_title・鎮座地欄', name_raw='山王神社',
             address_raw='滋賀県東近江市建部北町394', excerpt='山王神社／滋賀県東近江市建部北町394'),
        dict(url='https://www.post.japanpost.jp/cgi-zip/zipcode.php?city=1252051&id=99414&merge=2&pref=25',
             locator='八日市市建部北町の住所変更情報',
             municipal_change='旧八日市市から東近江市', town_raw='建部北町'),
    ),
    ('40', '大堰神社', '三井郡大刀洗町冨多1302'): (
        dict(url='https://www.qsr.mlit.go.jp/chikugo/archives/history/area/area4.html',
             source_kind='government_shrine_heritage_guide', locator='h3内のa[name=anchor031]と社名・全文かな',
             name_raw='大堰神社', reading_raw='おおぜきじんじゃ', excerpt='大堰神社（おおぜきじんじゃ）'),
        dict(url='https://oozekijinja.site/', source_kind='official_shrine_location_reference',
             name_raw='大堰神社', address_raw='福岡県三井郡大刀洗町冨多１３０２番地',
             excerpt='大堰神社 ／ 福岡県三井郡大刀洗町冨多１３０２番地'),
    ),
    ('37', '熊手八幡宮', '仲多度郡多度津町大字西白方200番地'): (
        dict(url=_KUMADE_BOOKLET, source_kind='tourism_booklet_reference',
             locator='PDF第2頁 B-4 ⑤の社名と全文ルビ', name_raw='熊手八幡宮',
             reading_raw='くま で はち まん ぐう', excerpt='熊手八幡宮 ／ くま で はち まん ぐう'),
        dict(url='https://www.town.tadotsu.kagawa.jp/soshikikarasagasu/kyoikuiinkaijimukyokusyougaigakusyuka/shakaikyoiku/2/565.html',
             source_kind='municipal_reference', locator='No.22 熊手八幡宮高麗犬の名称と所在地',
             name_raw='熊手八幡宮高麗犬', address_raw='多度津町大字西白方200(熊手八幡宮)',
             excerpt='熊手八幡宮高麗犬 ／ 多度津町大字西白方200(熊手八幡宮)'),
    ),
    ('39', '二社神社', '高知県吾川郡いの町柳瀬本村929番地'): (
        dict(url='https://niyodogawa.org/blog/niyodogawa/spot/11884/', source_kind='regional_editorial_reference',
             locator='節「二社神社とは」第一段落', name_raw='二社神社', reading_raw='にしゃじんじゃ',
             address_raw='高知県吾川郡いの町柳瀬本村',
             excerpt='二社神社（にしゃじんじゃ） / 高知県吾川郡いの町柳瀬本村'),
        dict(url='https://www.town.ino.kochi.jp/bunkazai/bunka_town_80/', source_kind='municipal_reference',
             locator='h2内rubyの「二社」「神社」と個別rt、所在地、冒頭', name_raw='二社神社',
             address_raw='いの町柳瀬本村', excerpt='二社（にしゃ）神社（じんじゃ） / いの町柳瀬本村'),
        dict(url='https://www.houjin-bangou.nta.go.jp/henkorireki-johoto.html?selHouzinNo=1490005002933',
             source_kind='government_corporate_register', name_raw='二社神社',
             locator='最新情報の法人番号、商号又は名称、本店又は主たる事務所の所在地',
             address_raw='高知県吾川郡いの町柳瀬本村９２９番地',
             excerpt='二社神社 / 高知県吾川郡いの町柳瀬本村９２９番地'),
    ),
    ('41', '金立神社', '佐賀市金立町大字金立３４１５'): (
        dict(url='https://tabi-bito.net/kinnryu-shrine-jogu/', source_kind='independent_site_visit',
             locator='主見出し及び上宮への現地参拝の記録', name_raw='金立神社',
             reading_raw='きんりゅうじんじゃ', excerpt='金立神社（きんりゅうじんじゃ）上宮'),
        dict(url='https://www.city.saga.lg.jp/bunka-sports/rekishi-bunkazai/4/3/2281.html',
             source_kind='municipal_reference', locator='金立神社上宮の見出し・所在地・史跡解説',
             name_raw='金立神社上宮', address_raw='佐賀市金立町大字金立',
             excerpt='金立神社上宮 ／ 佐賀市金立町大字金立 ／ 神殿・拝殿は県内でも珍しい石殿'),
        dict(url='https://saga-jinjacho.jp/%e9%87%91%e7%ab%8b%e7%a5%9e%e7%a4%be/',
             source_kind='official_agency', locator='当該社の神社名・鎮座地・社宝欄',
             name_raw='金立神社', address_raw='佐賀市金立町大字金立３４１５',
             excerpt='金立神社 ／ 佐賀市金立町大字金立３４１５ ／ 石造本社神殿拝殿（市文）'),
    ),
}


def _record_matches_publication(ref, fields):
    return (isinstance(ref, dict) and all(ref.get(key) == value for key, value in fields.items())
            and _hash(ref.get('page_hash')) and _date(ref.get('checked_at')))


def _joined_published_reading(ref, correction, facility):
    key = (facility.get('prefecture_code'), facility.get('listed_name'), raw_address(facility))
    sources = _PUBLISHED_READING_PAIRS.get(key)
    if (not sources or set(correction.get('changes', {})) != {'reading'}
            or (ref.get('address_raw') and 'address_raw' not in sources[0])
            or ref.get('reading_scope') != 'full_name'
            or not _record_matches_publication(ref, sources[0])):
        return False
    return all(any(_record_matches_publication(site, fields) for site in correction['references'])
               for fields in sources[1:])


def _joined_reading_reference(ref, correction, facility, entry):
    return (_joined_official_reading(ref, correction, facility, entry)
            or (entry.get('status') != 'excluded' and _joined_published_reading(ref, correction, facility)))


def _agency_reading_compatible(name,raw,scope,full):
    """Compare literal evidence, never construct a reading from a stem.

    An already supplied full reading may have only the stated shrine-name
    ending after the agency's stem. Prefix agreement cannot hide extra sounds.
    """
    try:stem=normalize_reading(raw)
    except (TypeError,ValueError):return False
    if stem==full:return True
    if scope=='full_name' or not full.startswith(stem):return False
    suffixes=[('神社',('じんじゃ','じんしゃ','しんじゃ','しんしゃ')),('神宮',('じんぐう',)),
        ('大社',('たいしゃ','だいしゃ','おおやしろ')),('宮',('ぐう','みや','きゅう')),('社',('しゃ','やしろ'))]
    endings=next((endings for suffix,endings in suffixes if name.endswith(suffix)),())
    return full[len(stem):] in endings


def correction_problems(correction,facility,entry,source=None):
    problems=[]
    if not isinstance(correction,dict):return ['invalid correction object']
    if correction.get('correction_kind')=='registered_name_image_full_reading':
        from njd.registered_name_image import image_correction_problems
        return image_correction_problems(correction,facility,entry,source)
    if correction.get('status')!='verified':return ['correction is not verified']
    if (source or {}).get('authority_status') in ('pending','unconfirmed'):
        problems.append('official agency listing authority remains unconfirmed')
    if entry.get('identity_review_required'):problems.append('facility identity still requires review')
    if correction.get('facility_id')!=facility['id']:problems.append('facility identity differs from correction target')
    if correction.get('expected_source_hash')!=entry.get('source_hash'):problems.append('correction is stale; acquired source changed')
    original=correction.get('original',{})
    expected=dict(name_raw=facility.get('name_raw'),reading_raw=entry.get('reading_raw'),address=raw_address(facility),listing_url=facility.get('listing_url'))
    snapshot_matches=original==expected
    if isinstance(original,dict) and set(original)==set(expected) and facility.get('native_source_id') and _url(original.get('listing_url')) and _url(expected['listing_url']):
        # Native facility identity and raw tuple/hash stay fixed even when a
        # CGI page adds pagination/session parameters. Keep the actual old
        # evidence URL; never rewrite it to a fabricated canonical URL.
        before=urlsplit(original.get('listing_url',''));after=urlsplit(expected['listing_url'])
        same_endpoint=bool(before.hostname) and (before.scheme,before.netloc,before.path,before.fragment)==(after.scheme,after.netloc,after.path,after.fragment)
        snapshot_matches=snapshot_matches or (same_endpoint and all(original[k]==expected[k] for k in ('name_raw','reading_raw','address')))
    if not snapshot_matches:problems.append('original source snapshot differs')
    if not correction.get('reason') or not correction.get('identity_match'):problems.append('missing correction reason or facility comparison')
    changes=correction.get('changes')
    if not isinstance(changes,dict) or not changes or set(changes)-{'surface','reading'}:
        return problems+['unsupported or missing correction changes']
    if any(not isinstance(v,str) or not v for v in changes.values()):return problems+['invalid corrected value']
    if any(ord(c)<32 or ord(c)==127 for c in changes.get('surface','')):problems.append('control character in corrected surface')
    if '<' in changes.get('surface','') or '>' in changes.get('surface',''):problems.append('corrected surface is not plain text')
    refs=correction.get('references')
    if not isinstance(refs,list) or not refs:return problems+['missing inspected references']
    authority,official_problems=_official_reading_authority(correction,facility);problems.extend(official_problems)
    article_context_present=any(isinstance(r,dict) and 'article_address_context' in r for r in refs)
    if article_context_present and (set(changes)!={'reading'} or entry.get('status')=='excluded'):
        problems.append('Article address context only supports reading corrections of non-excluded entries')
    booklet_context_present=any(isinstance(r,dict) and 'booklet_address_context' in r for r in refs)
    if booklet_context_present and (set(changes)!={'reading'} or entry.get('status')=='excluded'):
        problems.append('Numbered booklet context only supports reading corrections of non-excluded entries')
    csv_context_present=any(isinstance(r,dict) and 'csv_address_context' in r for r in refs)
    if csv_context_present and (set(changes)!={'reading'} or entry.get('status')=='excluded'):
        problems.append('CSV locality context only supports reading corrections of non-excluded entries')
    registry_present=any(isinstance(r,dict) and r.get('source_kind')=='government_corporate_register' for r in refs)
    name_supported='surface' not in changes;reading_supported='reading' not in changes;identity_supported=False
    for ref in refs:
        if not isinstance(ref,dict):problems.append('invalid reference object');continue
        if 'article_address_context' in ref:
            from njd.article_context import article_context_address
            if article_context_address(ref,facility) is None:problems.append('invalid explicit article address context')
        if 'booklet_address_context' in ref:
            from njd.booklet_context import booklet_context_address
            if booklet_context_address(ref,facility) is None:problems.append('invalid numbered booklet address context')
        if 'csv_address_context' in ref:
            from njd.csv_context import csv_context_address
            if csv_context_address(ref,facility) is None:problems.append('invalid same-record CSV locality context')
        if ref.get('source_kind')=='government_corporate_register':
            from njd.corporate import image_review_problems
            problems.extend(image_review_problems(ref))
        proof=ref.get('address_identity_proof')
        if (isinstance(proof,dict) and proof.get('kind')==REGISTERED_TOWN_PROOF
            and not registered_town_matches(ref,facility,entry,changes)):
            problems.append('registered name and parcel do not match the recorded official town row')
        if (isinstance(proof,dict) and proof.get('kind')==_UJITAWARA_KOAZA_PROOF
            and not _ujitawara_koaza_matches(ref,facility,entry,changes)):
            problems.append('Ujitawara shrine locality and full parcel do not match the recorded marker omission')
        if discovery_only(ref.get('url')):problems.append('discovery-only directory cannot serve as dictionary evidence')
        if not _url(ref.get('url')) or not ref.get('title') or not ref.get('source_kind'):
            problems.append('reference URL, title or source type missing')
        try:datetime.fromisoformat(ref.get('checked_at',''))
        except (TypeError,ValueError):problems.append('reference inspection date missing')
        if not ref.get('name_raw') or not ref.get('excerpt'):
            problems.append('reference name or actual excerpt missing')
        bound=(_reference_matches(ref,facility,entry,changes)
            or _linked_locality_reference(ref,correction,facility))
        nantan = isinstance(proof, dict) and proof.get('kind') == NANTAN_PROOF
        if nantan and not bound:
            problems.append('Nantan shrine identity differs from the inspected documents')
        joined=_joined_reading_reference(ref,correction,facility,entry)
        if (registry_present and bound and 'reading' in changes and ref.get('reading_raw')
            and ref.get('source_kind') in ('agency','official_agency')
            and ref.get('reading_scope') in ('full_name','partial_or_absent')
            and _url(ref.get('url')) and _url(facility.get('listing_url'))
            and urlsplit(ref.get('url','')).hostname==urlsplit(facility.get('listing_url','')).hostname
            and not _agency_reading_compatible(ref['name_raw'],ref['reading_raw'],ref['reading_scope'],changes['reading'])):
            problems.append('proposed registry reading conflicts with literal agency kana; prefix agreement alone is insufficient')
        if bound and ref.get('name_raw') and ref.get('name_raw') in ref.get('excerpt','') and (nantan or _literal_reference_address(ref)):
            identity_supported=True
        if bound and 'surface' in changes and ref.get('name_raw')==changes['surface'] and changes['surface'] in ref.get('excerpt',''):
            name_supported=True
        if 'reading' in changes:
            raw=ref.get('reading_raw','')
            try:
                if (bound or joined) and _normalized_reference_reading(ref)==changes['reading'] and raw in ref.get('excerpt',''):
                    reading_supported=True
            except (TypeError,ValueError):pass
    if not identity_supported:problems.append('no inspected reference explicitly identifies name and location')
    if not name_supported:problems.append('corrected name is not explicit in the inspected reference')
    if not reading_supported:problems.append('corrected full reading is not explicit in the inspected reference')
    return problems


def apply_corrections(data,document):
    if document.get('schema_version')!=1 or not isinstance(document.get('entries'),dict):
        raise ValueError('unsupported correction document')
    corrections=document['entries']
    if not corrections:return data
    result=copy.deepcopy(data);facilities={f['id']:f for f in result['facilities']};applied=[];pending=[];seen=set()
    for entry in result['entries']:
        correction=corrections.get(entry['id'])
        if correction is None:continue
        seen.add(entry['id']);facility=facilities[entry['facility_id']]
        source=result['collection'].get('sources',{}).get(facility.get('source_key'),result['collection'])
        problems=correction_problems(correction,facility,entry,source)
        entry['correction']=copy.deepcopy(correction)
        if problems:
            note=correction.get('reason','')
            references=correction.get('references')
            context_excluded=(entry.get('status')=='excluded' and isinstance(references,list)
                and any(isinstance(r,dict) and (
                    any(k in r for k in ('document_address_context','csv_address_context','booklet_address_context',
                                        'article_address_context','registered_name_variant'))
                    or (isinstance(r.get('address_identity_proof'),dict)
                        and r['address_identity_proof'].get('kind') in (REGISTERED_TOWN_PROOF, _UJITAWARA_KOAZA_PROOF,
                                                                       ISAHAYA_LOCALITY_PROOF, NANTAN_PROOF)))
                    for r in references))
            # A rejected contextual correction must not erase a durable
            # exclusion: otherwise a second application could approve it.
            if not context_excluded:
                entry['status']='pending';entry['reason']='; '.join(problems+[note if isinstance(note,str) else ''])
            entry['correction']['status']='needs_review';entry['correction']['validation_problems']=problems
            pending.append(entry['id']);continue
        changes=correction['changes']
        if 'surface' in changes:
            entry['surface']=changes['surface']
            # Only name-rendering defects can be resolved by a name reference.
            # Missing addresses, conflicting identities and multiple addresses
            # remain pending even when a reading/name is known elsewhere.
            name_can_be_resolved=bool(facility['name_raw'] or facility.get('native_source_id'))
            name_reasons={'control or layout characters in source name; explicit review required',
                          'source name uses an external glyph; Unicode correction requires references',
                          'missing name, address or municipality',
                          'regional agency name differs from linked detail name',
                          'annotated official name requires review'}
            name_only=facility['status']=='verified' or facility.get('reason') in name_reasons
            review_is_name_only=not facility.get('review_reason') or facility['review_reason'] in {
                'regional agency name differs from linked detail name','annotated official name requires review'}
            address_valid=facility['address'] and not any(ord(c)<32 or ord(c)==127 for c in facility['address'])
            if name_can_be_resolved and name_only and review_is_name_only and address_valid and facility['municipality'] and not facility.get('source_conflicts'):
                facility['status']='verified';facility['reason']=''
                facility['resolved_name_unicode']=changes['surface']
        if 'reading' in changes:
            entry['reading']=changes['reading'];entry['reading_source_kind']='reference'
            if correction.get('correction_kind')=='registered_name_image_full_reading':
                ref=correction['references'][1];entry['reading_url']=ref['url'];entry['checked_at']=ref['checked_at']
            reading_refs=[] if correction.get('correction_kind')=='registered_name_image_full_reading' else correction['references']
            for ref in reading_refs:
                try:matched=_normalized_reference_reading(ref)==entry['reading'] and ref.get('reading_raw','') in ref.get('excerpt','')
                except (TypeError,ValueError):matched=False
                if matched and (_reference_matches(ref,facility,entry,changes)
                                or _linked_locality_reference(ref,correction,facility)
                                or _joined_reading_reference(ref,correction,facility,entry)):
                    entry['reading_url']=ref['url'];entry['checked_at']=ref['checked_at'];break
        reading_resolved='reading' in changes
        if not reading_resolved:
            try:reading_resolved=normalize_reading(entry['reading_raw'])==entry['reading']
            except (TypeError,ValueError):reading_resolved=False
        entry['status']='verified' if facility['status']=='verified' and reading_resolved else 'pending'
        entry['reason']='' if entry['status']=='verified' else (facility['reason'] or 'reading still requires evidence')
        (applied if entry['status']=='verified' else pending).append(entry['id'])
    result['collection']['corrections']=dict(applied=sorted(applied),pending=sorted(pending),unmatched=sorted(set(corrections)-seen))
    return result
