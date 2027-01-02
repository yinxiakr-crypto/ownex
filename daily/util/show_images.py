from __future__ import annotations

import hashlib

# 1순위: 그 작가·전시의 대표 작품만 적습니다. 인물 사진은 넣지 않습니다.
CURATED_ARTWORKS = (
    {
        "keys": ("이중섭", "이건희컬렉션"),
        "images": (
            "https://commons.wikimedia.org/wiki/Special:FilePath/White_Ox.jpg",
        ),
    },
    {
        "keys": ("이응노", "김창열"),
        "images": (
            "https://commons.wikimedia.org/wiki/Special:FilePath/Water_Drops.jpg",
        ),
    },
    {
        "keys": ("겸재", "정선", "조선의 눈으로"),
        "images": (
            "https://commons.wikimedia.org/wiki/Special:FilePath/Inwangjesaekdo.jpg",
        ),
    },
    {
        "keys": ("바젤리츠", "Baselitz"),
        "images": (
            "https://cphoto.asiae.co.kr/listimglink/1/2026081303005078931_1786557650.jpg",
            "https://cdn.d-art.co.kr/news/photo/202608/6158_20585_835.jpg",
        ),
    },
    {
        "keys": ("솔 르윗", "Open Structure"),
        "images": (
            "https://img7.yna.co.kr/etc/inner/KR/2026/09/07/AKR20260907158500005_04_i_P4.jpg",
        ),
        "crop": (0.22, 0.20, 0.78, 0.825),
    },
    {
        "keys": ("유영국", "산은 내 안에"),
        "images": (
            "https://img.etoday.co.kr/pto_db/2026/08/20260826104110_2378468_1200_927.jpg",
        ),
    },
    {
        "keys": ("함양아", "정의되지 않은 파노라마"),
        "images": (
            "https://image.fnnews.com/resource/media/image/2026/08/10/202608101833210058_l.jpg",
        ),
    },
    {
        "keys": ("구정아", "우스모스"),
        "images": (
            "https://img2.yna.co.kr/photo/yna/YH/2026/08/31/PYH2026083109660001300_P4.jpg",
        ),
        "crop": (0.28, 0.06, 0.98, 0.90),
    },
    {
        "keys": ("건축투어",),
        "images": (
            "https://www.ddp.or.kr/usr/upload/board_thumb/zboardphotogallery105/20260402034626796.jpg",
        ),
    },
    {
        "keys": ("서도호", "Do Ho Suh"),
        "images": (
            "https://img9.yna.co.kr/etc/inner/KR/2026/08/26/AKR20260826025600005_06_i_P4.jpg",
            "https://img7.yna.co.kr/etc/inner/KR/2026/08/26/AKR20260826025600005_08_i_P4.jpg",
            "https://wimg.mk.co.kr/news/cms/202608/26/news-p.v1.20260826.577efb01720041388539c41e01feefe1_P1.jpg",
        ),
    },
    {
        "keys": ("하정우", "Either act or forget"),
        "images": (
            "https://cdn.d-art.co.kr/news/photo/202608/6078_20110_5951.jpg",
            "https://cphoto.asiae.co.kr/listimglink/1/2026081213003078121_1786507230.jpg",
            "https://cdn.d-art.co.kr/news/photo/202608/6078_20108_597.jpg",
        ),
    },
    {
        "keys": ("윤형근", "Yun Hyong"),
        "images": (
            "https://static-assets.artlogic.net/w_2020,h_1160,c_limit/exhibit-e/5d5eccf1a5aa2ced538b4567/d29ac3e5a751a8d182fec6cbab9d0e5a.jpeg",
            "https://img2.yna.co.kr/etc/inner/KR/2026/08/25/AKR20260825000900005_01_i_P4.jpg",
            "https://cphoto.asiae.co.kr/listimglink/1/2026082520403292481_1787658032.jpg",
        ),
    },
    {
        "keys": ("김보희", "TOWARDS", "There Was Light"),
        "images": (
            "https://cdn.d-art.co.kr/news/photo/202608/6205_20723_4955.jpeg",
            "https://img2.yna.co.kr/etc/inner/KR/2026/08/26/AKR20260826181400005_06_i_P4.jpg",
            "https://www.galleryhyundai.com/public/2026/08/26/18/24/58/6829f100-8b10-4015-8828-134e5dfcbd87.crop_large.jpg",
        ),
    },
    {
        "keys": ("김희천", "두더지들"),
        "images": (
            "https://sema.seoul.go.kr/common/imgFileView?thumbYn=N&FILE_ID=1018843",
        ),
    },
    {
        "keys": ("DDP 2026 가을", "서울라이트"),
        "images": (
            "https://festival.seoul.go.kr/resources/culture/img/editor/funSeoul/editor_20260820102209_83232.jpg",
        ),
    },
)

# 그 전시의 공식 페이지와 대표 그림만 적습니다. 다른 전시 사진은 넣지 않습니다.
OFFICIAL_SHOWS = (
    {
        "keys": ("서도호", "Do Ho Suh"),
        "page": "https://www.mmca.go.kr/exhibitions/exhibitionsDetail.do?exhId=202601200002041",
        "image": "https://img9.yna.co.kr/etc/inner/KR/2026/08/26/AKR20260826025600005_06_i_P4.jpg",
    },
    {
        "keys": ("하정우", "Either act or forget"),
        "page": "https://www.d-art.co.kr/news/articleView.html?idxno=6078",
        "image": "https://cdn.d-art.co.kr/news/photo/202608/6078_20110_5951.jpg",
    },
    {
        "keys": ("윤형근", "Yun Hyong"),
        "page": "https://www.pkmgallery.com/exhibitions/yun-hyong-keun5",
        "image": "https://static-assets.artlogic.net/w_2020,h_1160,c_limit/exhibit-e/5d5eccf1a5aa2ced538b4567/d29ac3e5a751a8d182fec6cbab9d0e5a.jpeg",
    },
    {
        "keys": ("김보희", "TOWARDS"),
        "page": "https://www.galleryhyundai.com/exhibition/view/12",
        "image": "https://cdn.d-art.co.kr/news/photo/202608/6205_20723_4955.jpeg",
    },
    {
        "keys": ("김희천", "두더지들"),
        "page": "https://sema.seoul.go.kr/",
        "image": "https://sema.seoul.go.kr/common/imgFileView?thumbYn=N&FILE_ID=1018843",
    },
    {
        "keys": ("Museum Encounters", "컬러 플랜트"),
        "page": "https://www.centrepompidou-hanwha.kr/",
        "image": "https://www.centrepompidou-hanwha.kr/upload/exhibition/2026/09/04/1788497418695_57.jpg",
    },
    {
        "keys": ("바젤리츠", "Baselitz"),
        "page": "https://sehwamuseum.org/exhibition/%ea%b2%8c%ec%98%a4%eb%a5%b4%ea%b7%b8-%eb%b0%94%ec%a0%a4%eb%a6%ac%ec%b8%a0/",
        "image": "https://cphoto.asiae.co.kr/listimglink/1/2026081303005078931_1786557650.jpg",
    },
    {
        "keys": ("옻나무에서 칠기로", "漆-"),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/161",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=1722",
    },
    {
        "keys": ("안동별궁", "시간의 겹"),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/184",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=1901",
    },
    {
        "keys": ("나전장의 도안실",),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/190",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=1967",
    },
    {
        "keys": ("샤갈, 너머의 여정", "Chagall, Ever Crossing"),
        "page": "https://www.centrepompidou-hanwha.kr/exhibition/detail?seq=174",
        "image": "https://www.centrepompidou-hanwha.kr/upload/exhibition/2026/11/11/1794395575231_64.jpg",
    },
    {
        "keys": ("레픽 아나돌", "기계 기억: 우주", "Machine Memoirs"),
        "page": "https://www.centrepompidou-hanwha.kr/exhibition/detail?seq=186",
        "image": "https://www.centrepompidou-hanwha.kr/upload/exhibition/2026/11/16/1794815620829_24.jpg",
    },
    {
        "keys": ("정원 프로젝트", "새겨지는 것들"),
        "page": "https://www.centrepompidou-hanwha.kr/exhibition/detail?seq=131",
        "image": "https://www.centrepompidou-hanwha.kr/upload/exhibition/2026/08/18/1787037076869_79.jpg",
    },
    {
        "keys": ("눈을 감으면",),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1616117",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1041348",
    },
    {
        "keys": ("사운드는 언제나 살아있다", "Sound Always Alive"),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1597141",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1036455",
    },
    {
        "keys": ("확산의 물결", "Waves of Diffusion"),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1607817",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1036112",
    },
    {
        "keys": ("요모조모 이슬기",),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1596752",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1036637",
    },
    {
        "keys": ("관조―추상", "관조-추상", "송수련컬렉션"),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1607616",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1039864",
    },
    {
        "keys": ("에퀴녹스", "추분_춘분"),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/194",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=1979",
    },
    {
        "keys": ("나무의 비밀", "소목장세미"),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/199",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=2017",
    },
    {
        "keys": ("Souvenirs", "장소의 기억들", "쇼윈도 #7"),
        "page": "https://craftmuseum.seoul.go.kr/exhibit/plan/view/207",
        "image": "https://craftmuseum.seoul.go.kr/common/exhibition/filedown?idx=2173",
    },
    {
        "keys": ("웨인 티보", "The Order of Things"),
        "page": "https://www.gncmedia.com/ko/exhibition/%EC%9B%A8%EC%9D%B8-%ED%8B%B0%EB%B3%B4-%EC%A0%84-the-order-of-things",
        "image": "https://www.gncmedia.com/ko/exhibition/download/19832/poster.jpg",
    },
    {
        "keys": ("The Longest Beginning", "가장 긴, 시작"),
        "page": "http://www.ddp.or.kr/index.html?act=view&bbsno=624",
        "image": "http://www.ddp.or.kr/var/filemanager/userfiles/261110_01_01.jpg",
    },
    {
        "keys": ("DDP in situ",),
        "page": "http://www.ddp.or.kr/index.html?act=view&bbsno=623",
        "image": "http://www.ddp.or.kr/var/filemanager/userfiles/261106_04_01.jpg",
    },
    {
        "keys": ("최형길", "Dream of a Life"),
        "page": "https://www.koreaartnews.com/",
        "image": "https://koreaartnews.cdn.presscon.ai/prod/125/images/20261125/1795610709460_352686612.jpg",
    },
    {
        "keys": ("취향가옥", "The Collectors", "WHAT'S ON", "슬로우 아트 데이"),
        "page": "https://www.daelimmuseum.org/",
        "image": "https://misulang.com/photo/poster/c0d57139f7_3cb5845e7b.jpg",
    },
    {
        "keys": ("빛과 유령의 항로", "Screening Series"),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1611868",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1037785",
    },
    {
        "keys": ("셰자드 다우드", "미래의 기억", "Shezad Dawood"),
        "page": "https://sema.seoul.go.kr/kr/whatson/exhibition/detail?exNo=1611868",
        "image": "https://sema.seoul.go.kr/common/imgFileView?FILE_ID=1037169",
    },
    {
        "keys": ("서울미디어시티비엔날레", "미디어시티비엔날레"),
        "page": "https://www.mediacityseoul.kr/ko/today",
        "image": "https://www.mediacityseoul.kr/media/pages/yesterday/projects/2026-2/10993c2623-1794538241/to-1-1000x.jpg",
    },
)

_used_hashes: set[str] = set()


def reset_used_images() -> None:
    _used_hashes.clear()


def _match(title: str) -> dict | None:
    text = title or ""
    for item in OFFICIAL_SHOWS:
        if any(key in text for key in item["keys"]):
            return item
    return None


def official_pages_for(title: str) -> list[str]:
    item = _match(title)
    return [item["page"]] if item else []


def official_image_for(title: str) -> str:
    item = _match(title)
    return item["image"] if item else ""


def curated_artworks_for(title: str) -> list[str]:
    text = title or ""
    for item in CURATED_ARTWORKS:
        if any(key in text for key in item["keys"]):
            return list(item["images"])
    return []


def curated_crop_for(title: str) -> tuple[float, float, float, float] | None:
    text = title or ""
    for item in CURATED_ARTWORKS:
        if any(key in text for key in item["keys"]):
            crop = item.get("crop")
            return tuple(crop) if crop else None
    return None


def art_hash(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def take_unique_art(data: bytes | None, *, allow_reuse: bool = False) -> bytes | None:
    if not data:
        return None
    if allow_reuse:
        return data
    digest = art_hash(data)
    if digest in _used_hashes:
        return None
    _used_hashes.add(digest)
    return data
