#!/usr/bin/env python3
"""Publication gate: local static checks plus remote owner approval verification."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
from datetime import datetime,date,timezone
import hashlib,json,os,re,sys,xml.etree.ElementTree as ET
from generate_site import projections,CATEGORIES,validate_text,validate_link_only_source,validate_paper_source,validate_article_source,validate_repository_source,validate_media_source
from editorial_depth import validate_reader as validate_editorial_depth
from reader_canonical import errors as canonical_reader_errors
from check_social import png_size, Head as SocialHead
from scout_feed import validate_scout,validate_events
from scout_pages import validate_editions,review_url,edition_url
from scout_research import validate_research
ROOT=Path(__file__).resolve().parents[1];SITE=ROOT/'site'
VERDICTS={'Essential','Worth studying','Interesting, unproven','Mostly recycled','Misleading','Not worth your time'}
STATES={'corroborated','partially corroborated','contradicted','disputed','unverified'}
RELATIONS={'examines same claim','extends','challenges','responds to','shares entity','informs architecture','related topic','companion'}
# This static site publishes only reviewed text assets. New asset formats require
# an explicit policy change, so an unfamiliar capture container fails closed.
PUBLIC_TEXT_EXTENSIONS={'.html','.json','.jsonld','.js','.css','.svg','.xml','.webmanifest'}
PUBLIC_TEXT_PATHS={'robots.txt','_headers','llms.txt','social/previews/home.png','social/previews/the-inbox-was-a-boundary.png'}
# Tony approved publication of this exact standalone source asset on November 7.
# This admits its fixed path and bytes, not Python files generally or execution.
PUBLIC_PINNED_TEXT_ASSETS={
 'reader89/og.png':'63ed6f612d913834bf24266257ab6fdc9d86c9c5f157019e46f34085c0c94dd6',
 'reader89/the-convergence-paradox.jpg':'e39fff4301cd9d4ecae6958c393af6cf27122c56025757f73c1e7e8b827129c5',
 'reader89/the-harness-keeps-the-receipt.jpg':'ad61028bd473dd44efb86f9cdb5fb582eccffabf651969993118c1bdd88a72b6',
 'reader89/the-intelligence-an-organization-inherits.jpg':'5f39b1c79afc2d5a77efb79fe047e6371df45f0511a1455a22df1fa03e8f81c0',
 'reader89/what-did-we-approve.jpg':'f916228c4f4cdc71b8264b5c3af16f5b955075336195585ebb3bc0c8f3da0d77',
 'social/originals/where-does-the-truck-go-on-your-day-off-link.jpg':'64215f93a05b333f7025dd6dca406621a917179719193f278e265d2c1c979656',
 'social/originals/where-does-the-truck-go-on-your-day-off-wide.jpg':'6ef3bfa171f689b7272250a61e6544a59fb129d64e190e4f74f3a5d06fdb4583',
 'reader88/move-the-mountain-keep-the-footing.jpg':'0b809c3b43132dc5cc9ee99d759482f3178adb76d2eefe04edeb4707db216e3b',
 'reader88/og.png':'0030c5293c5596b5f4df9378e9326e84f1ac177915e190a15ef6f630126b2bbe',
 'reader88/the-convergence-paradox.jpg':'dacffb9974bdd6077370d804c9b40d71257044dcb12f35c18c5b6abfa6920855',
 'reader88/the-harness-keeps-the-receipt.jpg':'5e2a1203bb7baf873ce56b0777ef3cbf05a3ecd8f8f9dc1a30bb97cc36d97450',
 'reader88/the-meter-is-not-the-measure.jpg':'02f2adcb4a19661325f3718f25ec1a3017ca24a0af1c5d7c5bea5d977a024451',
 'social/originals/who-got-tuesday-back-link.jpg':'78b480221eaba919c4594253ba19e622d88bd11226a1e194196c896ffb07da4b',
 'social/originals/who-got-tuesday-back-wide.jpg':'3abb91800f36b672ff0eedc64dcfcd5950784c950bd559a644b1508ce817ce7b',
 'reader87/cover.jpg':'ddac391dd854020efc7aa108c9ba4c0c89edfe419b04851c852414fb45915c6f',
 'reader87/interior.jpg':'ab3b450ff5b5270f8746e894c72b7405f5593a7ffcb4749d6379f66bcf2043cc',
 'reader87/let-intelligence-be-messy-make-authority-boring.jpg':'ecaeba1fc34026b18bf2442dc9d2dc436e631157ff9ec847bc565bd78531de6c',
 'reader87/og.png':'0edda67c65875a00c675a39d2b59a04355e35d5d691b031211faf998e28a551d',
 'reader87/the-frame-astra-left-out.jpg':'046cd6bd24cdb73b7602bcf9d155002ec2b31be9b86fc97d8b14a4cc423b97fa',
 'reader87/the-grader-is-part-of-the-harness.jpg':'86074ab07f6596ca760daf49992463d95fcd3ed7e1502beec65ad9255e9c5f84',
 'reader87/when-the-gate-moves.jpg':'034baea66ea3c3fb27094d767c0564b118001525f14f3189eeafdbcf027943a8',
 'social/originals/what-did-we-approve-link.jpg':'f916228c4f4cdc71b8264b5c3af16f5b955075336195585ebb3bc0c8f3da0d77',
 'social/originals/what-did-we-approve-wide.jpg':'f4725ed3f2a03f49724c6c9405c0016f68e7d5108cf9aed534d69d95cc0db891',
 # Original GhostMesh cards. Only these exact paths and JPEG bytes.
 'social/originals/a-challenge-is-not-a-verdict-link.jpg':'42c7bb3abab3db8c47fe3a0b5d86c2b091de039cec0a219153873537cb3eecc6',
 'social/originals/a-challenge-is-not-a-verdict-wide.jpg':'5b1fa88835ff6c7dbfb4fc57d7d115752583664a0abe11e7023b0c14cff6ef99',
 'social/originals/a-factory-that-grades-itself-still-needs-a-judge-link.jpg':'120c6d303bcf19feb8ac743e03933b2edfe12c81910a7883aa4ef2d3b51e305e',
 'social/originals/a-factory-that-grades-itself-still-needs-a-judge-wide.jpg':'49a22bd13421701152cff751511ee8d8367f6fd575eae33696fa212ff7128e4f',
 'social/originals/a-model-that-says-yes-is-not-necessarily-a-model-that-knows-link.jpg':'f5c4dd8b0c6524ec4698779b7b9d9750a3dd379455020ff83b19abc63d773946',
 'social/originals/a-model-that-says-yes-is-not-necessarily-a-model-that-knows-wide.jpg':'93cf1e449fc2c6feb0f8bd68b910bb0d498851377c9323ac669363a0ee09d930',
 'social/originals/a-scenario-is-not-a-singularity-link.jpg':'1852e1a1899373e6805cdd93b950ea2956ef14b6394849cc4d9cb5eccc64343e',
 'social/originals/a-scenario-is-not-a-singularity-wide.jpg':'30a9087ec7af32964cb9754a2d8fdf710d87738b0799beeb7f29839e07a9be27',
 'social/originals/a-smaller-model-can-win-the-job-not-the-benchmark-war-link.jpg':'7221423193065d4f30da80b55315d62721fa2fc447e8edf7a459fd4737ea8bdf',
 'social/originals/a-smaller-model-can-win-the-job-not-the-benchmark-war-wide.jpg':'e07449c51ae943249ce935ff0daeade6c36e10a52ab9c34f6639fda3f09a1041',
 'social/originals/a-wallet-is-not-a-mandate-link.jpg':'41c01494539bd9a2f8bf08c422a9c95e93b0a9bc1f8304bf57eb5d95fca02008',
 'social/originals/a-wallet-is-not-a-mandate-wide.jpg':'78f0aee8b8b8fa67aec4b556d2d450f4c1ffe8e7ebcc980760132bb39e20d237',
 'social/originals/an-open-agent-still-needs-an-operator-link.jpg':'5c115ea3ce1218d64628bf0c6735b61eca4eedca894b557c78652845fdb0f319',
 'social/originals/an-open-agent-still-needs-an-operator-wide.jpg':'922590c4e0658e4f6eab0b17fedd957bc2049df4653dd5e28a695d45b0b6ee67',
 'social/originals/ask-for-the-outcome-keep-the-boundary-link.jpg':'831f2c830d7a41071c4cbd211b9536a26aefe11639ad362f6f94b00dfed2b78e',
 'social/originals/ask-for-the-outcome-keep-the-boundary-wide.jpg':'bc8b73f7e4b7448af2661377bb463785b49696f06c538775c40642d1177790e8',
 'social/originals/autonomy-needs-an-interface-link.jpg':'31828142c12b715a47404643b071c739aa3604809576c8a66441c9474acffe16',
 'social/originals/autonomy-needs-an-interface-wide.jpg':'f3790389d5fe0d6b0e5f903f17d16dbd9affaa46c73e8f7dc19bc2783bb75ce0',
 'social/originals/better-models-still-need-boundaries-link.jpg':'1dc45e4a711b5fde002ebfb995d0daa52254e0b1e09229d0d6c1b129e79cc035',
 'social/originals/better-models-still-need-boundaries-wide.jpg':'599ff73ca323c0c0897caf4f778fc4e5472641343444744d483c10db8f21efad',
 'social/originals/beyond-vibe-coding-engineering-in-the-age-of-ai-agents-link.jpg':'0de2e1fed5c1b6fec3e11d8aaf569e6368266804d2f64dcbbebb916283945127',
 'social/originals/beyond-vibe-coding-engineering-in-the-age-of-ai-agents-wide.jpg':'d2b76d38bfc2b03652e308cf21e6818c2e5614d04599280b1c4638257672f5fe',
 'social/originals/claude-lean-and-the-riemann-hypothesis-link.jpg':'82adb449bbe1e8db7511075bb36210c6480bd1d0673abba41822a812dc2cdb1c',
 'social/originals/claude-lean-and-the-riemann-hypothesis-wide.jpg':'57c036e0b80638b1a0d65e7717efecd86f975c2c42dd447c8b5d019e33991d78',
 'social/originals/intelligence-changes-the-economics-of-coordination-link.jpg':'3dc4ea1a08a43fc8243539851935636b8a7d32529782c6197cbea0a6c5cc2650',
 'social/originals/intelligence-changes-the-economics-of-coordination-wide.jpg':'9b66c514cbb884ecb2bdb07e45ca4aca0f09deec2bccda3e2ba426261958213f',
 'social/originals/intelligence-finds-its-voice-link.jpg':'a9ddb9ac35b8b9d7fe66cc966b57838228628bf681651a9dae373a0c7fdc49e6',
 'social/originals/intelligence-finds-its-voice-wide.jpg':'c1fd0bb73a31b902ca236fd241bc581485ec0fe4669e8c55fdf0ca0df237623c',
 'social/originals/intelligence-is-accelerating-authority-must-not-drift-link.jpg':'012fc050fb61c4ac4a2abca3fe335116f0ca55122474c40a4bb55a20670d462d',
 'social/originals/intelligence-is-accelerating-authority-must-not-drift-wide.jpg':'17694f6b3b3718a9f8896f969fe14bee40be5779fd9ae5037577c43a946aa4ae',
 'social/originals/make-good-work-inspectable-link.jpg':'941ee6c033786162a8047b89796bd9148fd02fb765a7b91ff62d54115d1f67d6',
 'social/originals/make-good-work-inspectable-wide.jpg':'c1bdf3f8eb85bbc7fd2ca461468783c271dc63e48598553a312343edf9bd8dd6',
 'social/originals/more-skills-worse-agents-link.jpg':'4a3e2f4f7831c88e936479311fa831612f96fb465d3bf5d4ab191a386e54154c',
 'social/originals/more-skills-worse-agents-wide.jpg':'2ca51ce5a8cff8614b8c01c61a72927d4d6944b9e11c36a9f490aa1e974f6280',
 'social/originals/move-the-mountain-keep-the-footing-link.jpg':'9aa9eae8e1faf9b60dbeb955395ded2b4aebd7fe32a0cfe3ccb02618fba39774',
 'social/originals/move-the-mountain-keep-the-footing-wide.jpg':'529c74a5f5e36d73c0260ffb6ba8fe93cdf5d3550813f7d57f3dd59d7aab4ad1',
 'social/originals/offline-is-not-the-same-as-independent-link.jpg':'8d914e440c8bb36cd84931a861e484f0a63c9f4d23724dcefd2d8cecd1ddbcf1',
 'social/originals/offline-is-not-the-same-as-independent-wide.jpg':'6fc7681f4a81ed4307898cc5ee64acf87c1f6e7c8738de39e6e8679be98694ed',
 'social/originals/persistence-is-not-autonomy-link.jpg':'cf12ea132920cb8ae5f3e9262d93db99927bb91ca0a066984a824f1a553380c0',
 'social/originals/persistence-is-not-autonomy-wide.jpg':'0abfe993618be0d4bad46263bdb15b4c68be24307d5d242aa58264d3466620c2',
 'social/originals/readers-link.jpg':'42957f0e60f1220765966f4e6be2c78ed90aada819d2dba33c90c68026628b89',
 'social/originals/readers-wide.jpg':'3cac42ed67d77918f96bb199d3ebb54bf686a371ea6345b8fbbb3abb9941a1ee',
 'social/originals/replacing-cowork-is-a-test-not-a-title-link.jpg':'adbb4939802eafc1654376bbd36b48a48ea27b2ad74befd49bd0554740fd2d2d',
 'social/originals/replacing-cowork-is-a-test-not-a-title-wide.jpg':'9fce15a2f63a990d59889154addc2284ab1ad22c30aedcb66b8817fdb3dca141',
 'social/originals/the-1000-ai-workflow-is-a-routing-problem-link.jpg':'a2260d90a560845d403eb2eb5d1ea522ae678006b45822f09cff32f967c9d410',
 'social/originals/the-1000-ai-workflow-is-a-routing-problem-wide.jpg':'b216fcba46607a959d26447235d2be154e66770516982f3209536b40b92b8e5b',
 'social/originals/the-12gb-gpu-has-a-three-budget-problem-link.jpg':'00251e834391f4e67f7da7abdd915625b7a890a03d793d221484ac3f7e50dcbc',
 'social/originals/the-12gb-gpu-has-a-three-budget-problem-wide.jpg':'1bdbcb7bc2438cc53eb1a0bcdd88c226d121c8efe0781aa818c4d28258a9e07d',
 'social/originals/the-agent-a-company-owns-link.jpg':'c1122686d8ea88adb80e22c8aeb53176cdf5154ea12e2c133be09439243bc711',
 'social/originals/the-agent-a-company-owns-wide.jpg':'06e747ab13bb2dae39cd34479a1041cfcc0986cdb32c6caa6ead34569dfb1626',
 'social/originals/the-agent-that-remembers-why-it-changed-link.jpg':'446260e9e77d90daeba4885e42d9042fc6fb27c624158d1f5c701428e1ab788d',
 'social/originals/the-agent-that-remembers-why-it-changed-wide.jpg':'6f80c622df46cdeed7eed9f264b33a0f1b64f62745284dd14edc6e76707a150b',
 'social/originals/the-architecture-of-perception-link.jpg':'1c75d78c4eb9aacca67fb93019fcae0136458480bff33d990cee578af9b2aa6d',
 'social/originals/the-architecture-of-perception-wide.jpg':'06fed2e71781da38d3f0957edbd9d2654d5e0de9b8546865b7cbb8cd645addc8',
 'social/originals/the-best-agent-instructions-arent-instructions-link.jpg':'712fa4c8910cc9a1bbf5ceaedf01388ae25392e1c2d9700bc9a1276691a9c0c8',
 'social/originals/the-best-agent-instructions-arent-instructions-wide.jpg':'c79200583fa793d494b4033e157d8c0d1876457019b497d7c4d9860664100793',
 'social/originals/the-best-model-shouldnt-do-every-job-link.jpg':'a081ab31f02cb01af9bc1e445c21389255cb4f3b6fc948b35b974040249fb143',
 'social/originals/the-best-model-shouldnt-do-every-job-wide.jpg':'0898ba4a609e88f0d7bc27320d85678b76b862db695f19d4266bdd9301e9b013',
 'social/originals/the-boundary-is-bigger-than-the-box-link.jpg':'daffc7e82392649fa3b73f41595b4ca2069418d61d39c5412e26bbbab0ecaa8e',
 'social/originals/the-boundary-is-bigger-than-the-box-wide.jpg':'66203144bcdd0a491cf0c3f07f9ff61991b4b675349a1f4bd81993f71c762506',
 'social/originals/the-brakes-need-a-test-link.jpg':'25ce039d754158abc079d5ef39a47ee22a30c729392af633cdcb0c4d2c39644c',
 'social/originals/the-brakes-need-a-test-wide.jpg':'987c2d221bf8c5e9e91310e5bbe0c017f304e7a0ddc916e7affa6510b471cf35',
 'social/originals/the-cheap-answer-can-be-an-expensive-job-link.jpg':'5c72f193ae853e6c803538eddc25c9d7e1dbd6314eba5499191b96c114d9e782',
 'social/originals/the-cheap-answer-can-be-an-expensive-job-wide.jpg':'b6a503a08455fcb20f2766f152e1ea4187634cf6bef4bbf2faa45c5d045c4ef4',
 'social/originals/the-cockpit-is-not-the-control-plane-link.jpg':'af719eed8bc8498f5a1a41055abe18226f1fb5fc11a3ad3afa60bfe4ed15f2db',
 'social/originals/the-cockpit-is-not-the-control-plane-wide.jpg':'91855fa9d61d8f17df64ed2919fe193161fb3ada6efdd7354028ff962dec0bd9',
 'social/originals/the-commit-is-not-the-control-link.jpg':'f9c3e3a8777d3083eb3f37a4d50d1e028d74688206bbac05cc5dbfbe1d70c86c',
 'social/originals/the-commit-is-not-the-control-wide.jpg':'e19761ca628325d5a124ac21543454b1486d20446f6bc1ae133b1dd5ca5debec',
 'social/originals/the-context-advantage-has-a-ceiling-link.jpg':'c79f71659fb0679d6ad33bee76d5bcf84e81792cb984659ccade90643e784852',
 'social/originals/the-context-advantage-has-a-ceiling-wide.jpg':'4ce31cb74a37fb9a5db7c1fc13e9add8ebfeaa1756eeaa0b4519fcbbf1680086',
 'social/originals/the-cost-of-forgetting-where-the-tools-are-link.jpg':'1d0f63e2dad57a227847646ed345cc7ef377a25efc0a76b6283752304c72cd31',
 'social/originals/the-cost-of-forgetting-where-the-tools-are-wide.jpg':'0d0d97d21ef31615d2119b287318d9d61e84f93d3b3f8e34882de01de7e6b486',
 'social/originals/the-cost-of-forgetting-why-agents-keep-reading-the-same-world-link.jpg':'3cf5175e33028b2576e187dc433cc1b2c72c0889034b3e4320d8a2437f0bc62a',
 'social/originals/the-cost-of-forgetting-why-agents-keep-reading-the-same-world-wide.jpg':'afd02ab33fda89537914854d1ef1ad72b74dd8d2d3efc1dd2268cf7193706429',
 'social/originals/the-director-is-replaceable-the-scene-is-not-link.jpg':'51f3323da4c81893a4d907e2691fe247aeeda176788c7fa4015e94a69f8d232f',
 'social/originals/the-director-is-replaceable-the-scene-is-not-wide.jpg':'14505707282efeec91ac7cf8846c64c627b262915df3de2e7ef69fab0179048b',
 'social/originals/the-engine-is-not-the-service-link.jpg':'a66eb9c3d28ddacad351071bda1c946048dd3afa73fa4f5f86f614508968f6b7',
 'social/originals/the-engine-is-not-the-service-wide.jpg':'7a075787a4273dbd4179ee694d1f4b258d611083631f53071381d5eb4acadaa6',
 'social/originals/the-experiment-ran-did-the-research-advance-link.jpg':'2fcf006ea5a5c373180d88aa3e225cb50054759174b9cd52870cd0e491489954',
 'social/originals/the-experiment-ran-did-the-research-advance-wide.jpg':'0f01d1575a6bfa156337c6182622f4f4b519623821d7bfcfef69a0cea95d33a4',
 'social/originals/the-fleet-does-not-prove-the-forecast-link.jpg':'b2dbdb911ce772e08eec725a35f9ce649c35fa2dfbd5be475230a13eb0b838e3',
 'social/originals/the-fleet-does-not-prove-the-forecast-wide.jpg':'f5b841db85a93ca73140c28acda421608560f2d2529fa2936dd14f10a241612e',
 'social/originals/the-fleet-needs-a-control-plane-link.jpg':'aad0b960a564420b7779c3cc2658e0bf66bbd260c15c108cee0300ea55d23552',
 'social/originals/the-fleet-needs-a-control-plane-wide.jpg':'97471ed73d1fa821a45da6677081913f6fe5ad4a6728ac6188bfb4bb32517a89',
 'social/originals/the-frame-astra-left-out-link.jpg':'4728dd0d271605ae71039723e44e7ce9455ff93ccca84c44809d9891b2468605',
 'social/originals/the-frame-astra-left-out-wide.jpg':'91b7664224c17e5d731a4d6111b70c1993ff5d3817f6ba472c97ede4b5072478',
 'social/originals/the-funnel-is-not-the-frontier-link.jpg':'ec19e649931cf11f2f081ed9f116c8d29621d4954c49a24cea6fca7fec98e132',
 'social/originals/the-funnel-is-not-the-frontier-wide.jpg':'d0951953e08c2e38c82fe9a210ebae7dd53e6673f9938d911a1b9bdfcce4037c',
 'social/originals/the-grader-is-part-of-the-harness-link.jpg':'39b69b88b5b4b18ca71a54862ce4f1207b9679f99523c51cc623b145df479b8f',
 'social/originals/the-grader-is-part-of-the-harness-wide.jpg':'7969f2c9f1893c398ec053c711a7a0676ffd6b1b4e8953ce1f7acbc6c31bd4ba',
 'social/originals/the-harness-keeps-the-receipt-link.jpg':'ad61028bd473dd44efb86f9cdb5fb582eccffabf651969993118c1bdd88a72b6',
 'social/originals/the-harness-keeps-the-receipt-wide.jpg':'e96efb6632ce3129a3f8650e0d9eb77af914929adcfad6f5ef5594e6ab1a6c11',
 'social/originals/the-home-repo-is-a-map-not-a-monorepo-link.jpg':'d67703667cf5b19e7476e525f3767de0d7d89222491c9af6fc416f9fe9e911ea',
 'social/originals/the-home-repo-is-a-map-not-a-monorepo-wide.jpg':'b2e68645167441c989d7da8713353a1d2dd9acf67bf388fd2539db2afb41e54e',
 'social/originals/the-inbox-was-a-boundary-link.jpg':'9fecc31f0f01e40e80d30bef06e6564acea6bed1158b43be6c02649846f1d570',
 'social/originals/the-inbox-was-a-boundary-wide.jpg':'c39dec8f70d8172954227b626192f91994477d74f195361d2d0a2c1f35bc3361',
 'social/originals/the-key-was-the-boundary-link.jpg':'59a4e7acad4a1ae2f84ee86ccdb080788eab28510abbcefc1a823345a3577593',
 'social/originals/the-key-was-the-boundary-wide.jpg':'5669ae2f789e5d262088e19f77cb3dc8000fe89391540a2cfa0bc244e15651c9',
 'social/originals/the-label-the-box-and-the-bargain-link.jpg':'5fc187d7c100107cd80b89a6aee5c4994092c7299c6451f94237e74477f076b5',
 'social/originals/the-label-the-box-and-the-bargain-wide.jpg':'e5e349668871c0ef956ac1a5fd28ee70d77f12a6777606957abdf18b7ebef3a8',
 'social/originals/the-list-is-the-business-claim-link.jpg':'7a914844446b56184ae88fbe41622698656a7036d4e6c38953be24f5a6cc0917',
 'social/originals/the-list-is-the-business-claim-wide.jpg':'6d36e5541806a1dedea6879397800e9d69a252454a668ece45354914fb265a09',
 'social/originals/the-locks-still-hold-the-clock-has-changed-link.jpg':'3ecce250c7406239d57264365c10c9e2b5e5f0d05bb703c132ad43b295780db3',
 'social/originals/the-locks-still-hold-the-clock-has-changed-wide.jpg':'eaa06b8beba3581ec0f7eab598dd3107645312f076dd9cf8c38ca355da78c21d',
 'social/originals/the-machine-is-learning-to-improve-the-machine-link.jpg':'637f8d36ee9d2a6a64b64753f983c0b4de0c05c5cab025d8356e3c158d125d10',
 'social/originals/the-machine-is-learning-to-improve-the-machine-wide.jpg':'cb6bfa16314df7401f92b4c846e6127a60f7fb2f385992b451cd3591793881f5',
 'social/originals/the-microscope-is-not-a-soul-link.jpg':'17d71b14daa847eb883a026cc2ce97715771555b573f04f3ede5a2a5ef85bc6d',
 'social/originals/the-microscope-is-not-a-soul-wide.jpg':'9fe532bec5a0071c09bc2fe4473a0ac99768ab0caa953739c0d2e017ee901f38',
 'social/originals/the-missing-step-is-not-more-intelligence-link.jpg':'dd583ff1374369db06eae609c9bd52bebc6468d4aafac9722c783e0c09608733',
 'social/originals/the-missing-step-is-not-more-intelligence-wide.jpg':'dc9d5ea20b8743aedf742a8be88bf79542044fb320fc4fa56c2abe520a7875af',
 'social/originals/the-model-fits-does-the-intelligence-survive-link.jpg':'cd92066984a4bf62de2c163a7ea0386e0ae86a52f3c171ae26591fb7561c66cc',
 'social/originals/the-model-fits-does-the-intelligence-survive-wide.jpg':'37939b561237a38d13fc38e05125d9e4282940965f5bba8bce989cabb1678d62',
 'social/originals/the-model-is-not-the-demonstration-link.jpg':'5d26838f988d2a0c2afba0b2bdde6341963c049799985603a2ccd39961fdbece',
 'social/originals/the-model-is-not-the-demonstration-wide.jpg':'38e2b1f1871ff3d2b0f2174c090ee9c2978cbb2778503c10f04d32bae9b46f61',
 'social/originals/the-operator-is-part-of-the-denominator-link.jpg':'f18c218a4f8898259894cc2ea27c3da7d65c466c39135b77fd6dedbfd4ba54cb',
 'social/originals/the-operator-is-part-of-the-denominator-wide.jpg':'0814fe1ff37601ee1e80b0499df7176bcd328866db7c1a62f3a6264bb9f8ed73',
 'social/originals/the-page-is-part-of-the-proof-link.jpg':'b710fdffdf683379726f92fe9458944136626eedbec56eff98c71cd9ac55b34a',
 'social/originals/the-page-is-part-of-the-proof-wide.jpg':'e320e23b35c8132340b7f6a8dbb7a4eeca08213dff5509814e56f2c61b374e60',
 'social/originals/the-paper-is-not-the-experiment-link.jpg':'d01b86e3782297651f7c2baee98a7ca4486aa9c1b6f71aca75f97577acba756f',
 'social/originals/the-paper-is-not-the-experiment-wide.jpg':'471640e61f4922cc9600704e297d131c2aee6676db489d93ed05a83de2af2e36',
 'social/originals/the-parallel-result-is-not-the-product-link.jpg':'8ea40a9f2c4a5a065780c653f46cad8f9e9b4e30cc1658112018800258e10172',
 'social/originals/the-parallel-result-is-not-the-product-wide.jpg':'d726ff9213e3bf95d81e1bb9f9e3d7ffb2f8239dcbc3784f0a350b55839a9373',
 'social/originals/the-playbook-may-be-reproducible-link.jpg':'956a5af242e5bb217ff252239a3360363f9f25e90db4e77f8e3cd1997179109b',
 'social/originals/the-playbook-may-be-reproducible-wide.jpg':'a6794c38f6876c07d548be13c17ff24cc98f4f0e544de64b8b70f4ce0c36c6b2',
 'social/originals/the-robot-is-the-easy-part-link.jpg':'e421e901bec6a14b8e0658eec1ba3015e7758cf93fb93b0f5b21ddc533de0c87',
 'social/originals/the-robot-is-the-easy-part-wide.jpg':'3893d60b01840cca2da7b4bdf97aa67aaf5a521c623084d90d6ee1746be2533f',
 'social/originals/the-router-is-not-the-organization-link.jpg':'4ed370ccc6448a8ea44f1987e6b1cfcd8eb51fd118307cca933eca2e07b24ebc',
 'social/originals/the-router-is-not-the-organization-wide.jpg':'a742a753ede9967dfe2a80eb8cf1b838fa461b697c630c91feb052a23cc8b9f8',
 'social/originals/the-scan-never-reached-the-login-link.jpg':'bfb9d712bd7b038d449727bf47f0bd27ad0a49d66c3935341d0a1a3a6a6701ef',
 'social/originals/the-scan-never-reached-the-login-wide.jpg':'9ba8a59eedec151512e6aba638bf03dba6b162f7d7103e5c4946277ddcaf0c35',
 'social/originals/the-score-is-not-the-system-link.jpg':'4454a85ea4e112d15ce504e36a5e1243abf53f82b492dfee0bd014a662ed2339',
 'social/originals/the-score-is-not-the-system-wide.jpg':'8a2598556f5703122db8d9a836d6a5ae24fd6e109cf3325deb9b207dc08fc38d',
 'social/originals/the-second-brain-still-needs-a-judgment-link.jpg':'b894492a9513e94d50bdf129aa2698f99eb20aa609f568c3815204b8e916e8a5',
 'social/originals/the-second-brain-still-needs-a-judgment-wide.jpg':'d1203f4e3dbeae8d8d25cec5347cff5dd91dc7a6723004a7a1d274942b3c6c8b',
 'social/originals/the-session-count-is-not-the-system-link.jpg':'b2b2cfb2ca2a64bc9526821ab20c9741e77fa02fc0705d0be0bf3a9e2f0e44a9',
 'social/originals/the-session-count-is-not-the-system-wide.jpg':'9ce0067ab0e2a3dd597015ecd3fe1cbbfa9db3c126d723afaab10b0db171dd78',
 'social/originals/the-small-fix-is-a-boundary-link.jpg':'c42e8973526eb64daa825a8f54286e02fb2d02b0b2f9adb3443f995ab79eba38',
 'social/originals/the-small-fix-is-a-boundary-wide.jpg':'ff50914a789de22acd4cef621611b205d478c3987e32c8a07514efab65280b40',
 'social/originals/the-stop-button-is-outside-the-chat-link.jpg':'c9c2085d278ad962eb7e27055bd4fd9693575324f7e48310fa24722884e35eb7',
 'social/originals/the-stop-button-is-outside-the-chat-wide.jpg':'b8356132d64eb612cb8ccdf2f5cdcb088bee643dc11c1931bad3e483a578a5d8',
 'social/originals/the-success-hid-the-failure-link.jpg':'d0c64b9317f8d693c27679ab0b9c28e125090a859521276afaac16fa837117a6',
 'social/originals/the-success-hid-the-failure-wide.jpg':'427697fe439daea29e0aabc66cded73db1fc0b78aed501937938ddb211abd699',
 'social/originals/the-taste-is-in-the-loop-not-the-prompt-link.jpg':'cd728392a191bfee4f44a516779d8bf01be671be5bceaf90eb27600298cd6f28',
 'social/originals/the-taste-is-in-the-loop-not-the-prompt-wide.jpg':'b2a1411ac07b268ffb92e42c4f7342f85f06c0f1c254bc7690035d88080c7bfe',
 'social/originals/the-test-must-name-its-target-link.jpg':'a32eb721de586bed5bed58015369ada34e7c4921c5b94c3327031b12d0d6d974',
 'social/originals/the-test-must-name-its-target-wide.jpg':'c64cc0879ad5f2d1a37629c175e7b3883d2662c6466cda5fe8e226a4956f4a43',
 'social/originals/the-threshold-is-a-claim-not-a-test-link.jpg':'080b40283cd992a0f56cf714447a19a58b249c8fd02446e30fba3659449c60ec',
 'social/originals/the-threshold-is-a-claim-not-a-test-wide.jpg':'7f3cceebc69ec9f20d6692fb02f669093decad77828fd37072a46292c69bacbe',
 'social/originals/the-warning-is-not-a-ballot-ruling-link.jpg':'343b2a508a7ad8702627b2c2bb5042416547fd5884200200d3fce6d99d5e2b87',
 'social/originals/the-warning-is-not-a-ballot-ruling-wide.jpg':'e7076c68b31188030955bfcd94b289c48915340f152bf0f08e432adf3b29b08d',
 'social/originals/the-whole-machine-is-the-accelerator-link.jpg':'84d7a7e6d988fd3916328086a9865adbd359a6581d9c88cc33e25cb6d0c3d3c9',
 'social/originals/the-whole-machine-is-the-accelerator-wide.jpg':'921ddca06e203cd02409de58eced5b82ab94311b4c59ed4fdbd51b49468f30c5',
 'social/originals/two-sparks-do-not-make-a-cloud-link.jpg':'948529416e3424abd6a85bdbe722f66c35bb2143037ef176bd291c8c5aa370f5',
 'social/originals/two-sparks-do-not-make-a-cloud-wide.jpg':'2eb0bfcc86fb8c417e5ead6501c39e30eba2a421f4b715aba25f3698ebfa6980',
 'social/originals/uncensored-private-or-sovereign-link.jpg':'357cabfa65e88c0e26b902e86986db5afa947a977b138259a5f5ef49755fd9ad',
 'social/originals/uncensored-private-or-sovereign-wide.jpg':'fcba0521cbda05bbb2b23e5c6b798da8c2e377b97499a2d11502b4cf4ab2b4f2',
 'social/originals/unsupervised-is-a-permission-link.jpg':'93f273376b2573d6bd7fb3a342f8931c7b192b4c99814e2175cfa6933bb0019c',
 'social/originals/unsupervised-is-a-permission-wide.jpg':'6c6ed965ff7848ecdba72cec775a0ede2fcfc6c7e9345e2bf00bf09eb1c8198a',
 'social/originals/what-a-swarm-makes-us-see-link.jpg':'524187e585053e9bae37866be4e2d230755ee7716dab5c430d2ca6ab80186267',
 'social/originals/what-a-swarm-makes-us-see-wide.jpg':'dc035197364795032ca25e29473c14b1f006f84a35404a85862d313498354565',
 'social/originals/what-arete-27b-bias-test-measures-link.jpg':'15cc9647aee7a2807d8aaa759611624e6a14590e0298ae9963bc922380bb8535',
 'social/originals/what-arete-27b-bias-test-measures-wide.jpg':'7d01ea5edb68da6dac840f4f5ef60530192f87dd1cf95e1c051e72c9f3593455',
 'social/originals/when-a-successful-run-is-still-waiting-link.jpg':'66d2d28f2595fd3c150076441c36f57d1aff1994f29eba9c0351ce216832dfe2',
 'social/originals/when-a-successful-run-is-still-waiting-wide.jpg':'535662d8788c9ebace8ff85ea66d00b6cb91ea212aa44efe619523f7ae710ace',
 'social/originals/when-agents-become-the-customer-link.jpg':'4ec6f7d33afce1c7d775ff21aba30852c296e3babae9705e766ef76519db5cb9',
 'social/originals/when-agents-become-the-customer-wide.jpg':'33c450e56fa7f5676a185d2a06a9c7bc1aac9e362fba8018243d45cc899791d2',
 'social/originals/when-code-gets-cheap-ambition-becomes-the-test-link.jpg':'7c01f4f87f7d8e017c7dc2229375c70dd28525bd64c73242c04b40b944b7059c',
 'social/originals/when-code-gets-cheap-ambition-becomes-the-test-wide.jpg':'fb8aed22a7236f4397471130c24b55db78e5cb28260468710d043595ed7e5c42',
 'social/originals/when-code-gets-cheap-where-does-the-work-wait-link.jpg':'df2ca85342d1819904c26f67c5b423dac3bcc3fea36404589d437c0bf604fc6f',
 'social/originals/when-code-gets-cheap-where-does-the-work-wait-wide.jpg':'6c19cd68a1e8acc062f0b3587e39ed364f67ebe9dcf5408a4401fe4532dc70de',
 'social/originals/when-every-ai-website-looks-good-link.jpg':'5ec0240c1746a426d0aa39520b5df8894f28249682ac52b66203291d4b10e791',
 'social/originals/when-every-ai-website-looks-good-wide.jpg':'056ec962b2c08601fc37bed509d015dcc1335e36b36879c86bde133cdeace531',
 'social/originals/when-software-becomes-legible-link.jpg':'593462ea759f7ebabe42fc1591fd1466d4ce27dbdc79fa556f8935edce52c8f6',
 'social/originals/when-software-becomes-legible-wide.jpg':'a337b1f568240d1b76188cffa9e0691b134e10c4eb4075eee7ea06f4700ebeeb',

 'reader86/hero.jpg':'e57db844bc16accb9aa28429860c20dbef42aa3d65a30163fad918fa789bc403',
 'reader86/og.png':'27ba5046720c7987eaa1e140cf3faae2bffcff130ef203d58082ca3540a73495',
 'reader86/original.png':'9c8ba765dc58ae2840dfa5e821b71e4babc65a874dfc81703b459cebb2db1b74',
 'reader86/clone.png':'8e6c700af7c981326446d86b4806548023b13ee31482b88b62aeab8e3e3928bc',
 'reader86/delta.png':'8d0c0a88c1f1a4968f0c5cfa47f8737a4c4efa2608fc929d13301832a9f5e0af',
 'reader86/r85.jpg':'80f7f0a26c3e205a9c84216262b79681b2f22cac5b459f08204cf23c72e20951',
 'reader86/r83.jpg':'dcbae31b9c88f304ce7ce89a6292ec0b0045374033782ecd421e153be4471c2a',
 'reader86/w118.jpg':'23c8e08e4eac7d8979317f1e4aa35712098d66c6733aa454e53be6230ebd163b',
 'reader86/w119.jpg':'5da3420de59c98cc3d61e9bcbf12347a4d6d9057e08a41a08d056829c9e30343',
 'reader85/hero.png':'4c37ae15ee3fa9daf3b263478e16c84d96a2199c72cd7dced516cc7b8a32bdf9',
 'reader85/participant-transfer.png':'ed68a8cc9e2355cd3ac6d212989fe630ff193cc9768d40a8eb2ed1606901e4d2',
 'reader85/og.png':'3e7c22018dac59f3caea2e14e899859520fdff1dd74f9da6655082e5f2e2234e',
 'reader85/generation-retrieval.png':'86d5408298c70e140b4f7168093830d429e9d92b1223e9c97821df6f4143ba0d',
 'reader85/context-window.png':'a2927927a10333512faff1b9ec4764df2ba46b8810c1112b5365427856a71227',
 'reader84/og.png':'0935f08ce5fcb3a259a9c87369f8068c92097fc6cd5584c7e115032b2122522d',
 'reader83/og.png':'c84af70d65c1b9bcfe3ce60fce5f9ca20a6688c4e682c108163d96a9abbce3a4',
 'reader82/og.png':'5d7a3649d6f077d2c283ea548b2813570ed1bba1bb4d33059494e0d733fc7bfc',
 'reader81/og.png':'ad7372722414a3d0ae72ed310b4d94e1101a590df518698f2e1321e20cdb1a51',
 'reader80/og.png':'6c5038345628502902538af133ce6cbfde91acd1872ed362b31de6e22e4e9d2c',
 'reader79/og.png':'c44992220323ebdceecee9ef3367e2cad19789122b3fa983fd49b1397d059d0c',
 'reader78/og.png':'1d2706b66db5127b2ab2580ff013d3a18859b3cd9b28600808bf0e0f06709b64',
 'reader77/og.png':'28586646e34aeebe32e6e80e74562a3ff4f7e4b743af210ce8396a3a20b35ea0',
 'reader76/og.png':'d9239a0cd964fd0294f42c9ea20956fc6819f7e3c12b4aebd46c0ff956caf276',
 'reader71/hero.png':'c19e4cfca32dfbad31af4d87def7757d0d4fa181fbae9000612df35acbe83164',
 'reader71/square.png':'ebb29949c1f01cd8e8720cf5e72f028013812bc52f6169b78b975defeacc5db9',
 'reader71/og.png':'51becffbfceee3d071500923ebac4670958befb4231c447be389e5524e76ec7c',
 'assets/when-code-gets-cheap-verified-delivery-qwen.png':'444f77a9fc830efec614ed9325c82dcdf64c071ae91e1e751bfa7aebf6bb7054',
 'scout/essays/the-page-left-the-context/retention-probe.py':'1141bbf0efe11407c45455d412067f551fe1304df8ae92f15d5f13ef606010a6'
}
SOURCE_EXTENSIONS=set('.vtt .srt .sbv .ass .ssa .sub .ttml .dfxp .scc .sami .smi .lrc .srv1 .srv2 .srv3 .json3 .mkv .mka .mks .mp4 .m4a .m4v .mp3 .webm .wav .wave .mov .qt .ogg .ogv .oga .opus .flac .aac .aiff .aif .avi .wmv .wma .asf .flv .f4v .mpeg .mpg .mpe .m2v .ts .mts .m2ts .3gp .3g2 .vob .amr .ape .ac3 .aax'.split())
def chapter_label_errors(raw,published):
 """Forward-only navigation lint; do not retroactively rewrite historical Reader pages."""
 if published < '2026-11-01':return []
 chapter_labels=re.findall(r'class="chapter"[^>]*>.*?<h3>(.*?)</h3>',raw,re.S)
 if not chapter_labels:return []
 labels=[re.sub(r'<[^>]+>','',label).strip() for label in chapter_labels]
 errors=[]
 if len(labels)!=len(set(label.casefold() for label in labels)):errors.append('repeated video chapter labels')
 if not all(len(label)>=9 for label in labels):errors.append('chapter labels too generic')
 return errors

def capture_signature(data):
 return (data.startswith((b'\x1a\x45\xdf\xa3',b'OggS',b'fLaC',b'ID3',b'FLV',b'#!AMR',b'WEBVTT'))
         or data[:4] in (b'RIFF',b'FORM')
         or data[4:8] in (b'ftyp',b'moov',b'mdat')
         or data.startswith((b'\x00\x00\x01\xba',b'\x00\x00\x01\xb3')))
def new_reader_canonical_errors(reader, authored):
 """New-Reader-only guard: fail before publication, never rewrite history."""
 if reader['editorialOrder'] < 51:return []  # #51 is order 50 and remains immutable.
 slug=reader['slug'];errors=[]
 if not isinstance(reader.get('archiveCall'),dict):
  errors.append(f'{slug}: new Reader archiveCall must live in catalog, not a Python registry')
 if authored.count('<p class="gm-publication-status" data-gm-release-status="">')!=1:
  errors.append(f'{slug}: new Reader needs one projected publication-status marker before independent review')
 return errors

def public_asset_pins(site, readers, root):
 # Historical approvals remain exact. New reviewed art must never replace a pin.
 from reader_artwork import forward_artwork_pins
 pins = PUBLIC_PINNED_TEXT_ASSETS.copy()
 last = max(int(m[1]) for path in pins if (m := re.fullmatch(r'reader([1-9][0-9]*)/og[.]png',path)))
 for reader in readers:
  if reader['editorialOrder'] < last:
   continue
  added = forward_artwork_pins(site, reader, root)
  if pins.keys() & added.keys():
   raise ValueError('Reader artwork collides with an existing public asset')
  pins.update(added)
 return pins

def forward_reader_artwork_errors(root, reader, html, host, pins=None):
 """Use the existing article artwork and pinned asset policy, forward only."""
 if reader.get('editorialOrder',0)<75:return []
 slug=reader['slug']; number=reader['editorialOrder']+1; prefix=f'reader{number}'; errors=[]
 def need(ok,msg):
  if not ok:errors.append(f'{slug}: {msg}')
 head=SocialHead();head.feed(html)
 route=f'/{prefix}/og.png'; url=host+route
 for key,value in {'og:type':'article','og:title':reader['title'],'og:url':host+'/'+slug+'/',
                   'og:image':url,'og:image:width':'1200','og:image:height':'630',
                   'twitter:card':'summary_large_image','twitter:image':url}.items():
  need(head.meta.get(key)==[value],f'article-specific social metadata {key}')
 need(head.canonical==[host+'/'+slug+'/'],'social canonical identity')
 for key in ('og:description','og:image:alt'):
  vals=head.meta.get(key,[]);need(len(vals)==1 and len(vals[0].strip())>=20,f'meaningful {key}')
 image=root/'site'/route.lstrip('/'); payload=image.read_bytes() if image.is_file() else b''
 digest=hashlib.sha256(payload).hexdigest()
 need(bool(payload) and png_size(payload)==(1200,630),'decodable 1200x630 article share image')
 if pins is None:pins=PUBLIC_PINNED_TEXT_ASSETS
 need(pins.get(route.lstrip('/'))==digest,'share image exact-byte asset allowlist admission')
 manifest=root/'content/reader-artwork'/f'{prefix}-art-manifest.json'
 try:
  m=json.loads(manifest.read_text()); og=m['published']['og']; masters=m['masters']
  need(m['reader']==reader['id'] and m['schemaVersion']==1,'artwork manifest Reader identity')
  need(og['url']==route and og['sha256']==digest and og['dimensions']==[1200,630],'artwork manifest share image binding')
  need(isinstance(masters,dict) and bool(masters),'original artwork master required')
  for name,entry in masters.items():
   if not re.fullmatch(r'[a-z][a-z0-9-]*',name):raise ValueError('invalid master name')
   master=root/'content/reader-artwork'/f'{prefix}-{name}-original.png'
   need(master.is_file() and hashlib.sha256(master.read_bytes()).hexdigest()==entry['sha256'],'artwork master hash binding')
 except (OSError,ValueError,KeyError,TypeError,AttributeError):
  need(False,'valid original artwork manifest required')
 return errors

def source_custody_errors(reader):
 """Check honest public receipt labels; private evidence itself stays outside Git."""
 slug=reader['slug'];receipt=reader.get('legacyReceipt') or {};custody=receipt.get('custody') or {}
 errors=[]
 if not custody.get('status') or not custody.get('note'):
  errors.append(f'{slug}: source custody status and limits required')
 source=receipt.get('source') or {}
 if source.get('url')!=reader['source'].get('url') or source.get('videoId')!=reader['source'].get('videoId'):
  errors.append(f'{slug}: receipt source identity mismatch')
 pack=receipt.get('reasonPack') or {}
 if custody.get('status')=='qualified-private-pack-verified':
  if pack.get('verification')!='pass' or not re.fullmatch(r'[0-9a-f]{64}',pack.get('manifestSha256','')):
   errors.append(f'{slug}: verified pack claim lacks a manifest digest')
 else:
  if pack.get('verification')=='pass':errors.append(f'{slug}: unverified custody claims pack verification')
  inspection=receipt.get('sourceInspection') or {}
  if not all(inspection.get(k) for k in ('method','caveat','publicationBoundary')):
   errors.append(f'{slug}: limited source inspection needs method, caveat and privacy boundary')
  if not any(re.fullmatch(r'[0-9a-f]{64}',v) for k,v in inspection.items() if k.lower().endswith('sha256') and isinstance(v,str)):
   errors.append(f'{slug}: limited source inspection needs a retained-source digest')
 return errors
class Page(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.ids=[];self.links=[];self.text=[];self.hide=0;self.tags=[];self.frames=[]
 def handle_starttag(self,t,attrs):
  a=dict(attrs);self.tags.append((t,a))
  if t in ('script','style'):self.hide+=1
  if a.get('id'):self.ids.append(a['id'])
  for k in ('href','src'):
   if a.get(k):self.links.append(a[k])
  if t=='iframe':self.frames.append(a)
  for k in ('content','alt','title','aria-label'):
   if a.get(k):self.text.append(a[k])
 def handle_endtag(self,t):
  if t in ('script','style'):self.hide-=1
 def handle_data(self,d):
  if not self.hide:self.text.append(d)
def check(root=ROOT, *, local_only=False):
 site=root/'site';errors=[]
 event_pr=None
 draft_pr=False
 if os.environ.get('GITHUB_EVENT_NAME')=='pull_request':
  try:
   event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
   event_pr=event['number']
   if not isinstance(event_pr,int) or isinstance(event_pr,bool) or event_pr<1:raise ValueError
   draft_pr=event['pull_request']['draft'] is True
  except (OSError,KeyError,ValueError,TypeError):
   return ['GitHub pull request identity unavailable for editorial gate']
 require_merged=os.environ.get('GITHUB_EVENT_NAME')=='push' and os.environ.get('GITHUB_REF')=='refs/heads/main'
 # Reject links before parsing any public file; never read through to a private target.
 links=[p for p in site.rglob('*') if p.is_symlink()]
 if links:return [f'Public symlink: {p.relative_to(site)}' for p in links]
 def require(ok,msg):
  if not ok:errors.append(msg)
 try:data=json.loads((root/'content/catalog.json').read_text());validate_text(data)
 except (ValueError,KeyError) as e:return ['Catalog: '+str(e)]
 try:
  scout=validate_scout(json.loads((root/'content/scout-public.json').read_text()))
  editions=validate_editions(json.loads((root/'content/scout-editions.json').read_text()),scout)['editions']
  research_source=json.loads((root/'content/scout-research.json').read_text())
  release_events=validate_events(json.loads((root/'content/public-release-events.json').read_text()),data,scout,research_source)
  research=validate_research(research_source,scout,release_events,root)
 except (ValueError,KeyError,TypeError,FileNotFoundError) as e:return ['Scout/feed source: '+str(e)]
 def timestamp(value, label):
  try:
   parsed=datetime.fromisoformat(value.replace('Z','+00:00'))
   require(parsed.tzinfo is not None,label+': timezone required')
   if parsed.tzinfo:require(parsed<=datetime.now(timezone.utc),label+': future timestamp')
  except (ValueError,TypeError):errors.append(label+': invalid timestamp')
 readers=data['readers'];ids={r['id'] for r in readers};slugs={r['slug'] for r in readers}
 try:pins=public_asset_pins(site,readers,root)
 except (OSError,KeyError,ValueError,TypeError,AttributeError):
  return ['Reader artwork inventory or image bytes are invalid']
 baseline=json.loads((root/'docs/baseline-audit.json').read_text())['readers']
 require({r['slug'] for r in baseline}<=slugs,'Existing permalink removed')
 require(len(ids)==len(readers)==len(slugs),'Duplicate Reader identity')
 require(data['schemaVersion']==1,'Unknown schema version')
 all_claims=[c['id'] for r in readers for c in r['claims']]
 require(len(all_claims)==len(set(all_claims)),'Duplicate global claim identity')
 pages={}
 for p in site.rglob('*.html'):
  raw=p.read_text();a=Page();a.feed(raw);pages[p]=a
  require(len(a.ids)==len(set(a.ids)),f'Duplicate HTML ID: {p.relative_to(site)}')
  require('—' not in ''.join(a.text),f'Em dash in rendered strings: {p.relative_to(site)}')
  if p.name=='index.html':require(any(t=='link' and x.get('rel')=='canonical' and x.get('href')==data['host']+'/'+str(p.parent.relative_to(site)).replace('.','').strip('/')+('/' if p.parent!=site else '') for t,x in a.tags),f'Canonical URL: {p.relative_to(site)}')
  for frame in a.frames:require(frame.get('src','') in ('','about:blank'),f'Player loads before opt-in: {p.relative_to(site)}')
 for p,a in pages.items():
  for href in a.links:
   u=urlsplit(href)
   if u.scheme or u.netloc:continue
   target=site/u.path.lstrip('/') if u.path.startswith('/') else p.parent/u.path
   if not u.path:target=p
   if target.is_dir():target=target/'index.html'
   require(target.is_file(),f'Broken local link {p.relative_to(site)}: {href}')
   if u.fragment and target in pages:require(unquote(u.fragment) in pages[target].ids,f'Broken fragment {p.relative_to(site)}: {href}')
 for old in baseline:
  p=site/old['slug']/'index.html';raw=p.read_text()
  require(set(old.get('anchorIds',[]))<=set(pages[p].ids),'Historical anchor removed: '+old['slug'])
  require(re.findall(r'data-start="(\d+)"',raw)==old.get('chapterStarts',[]),'Chapter timestamps drift: '+old['slug'])
 for r in readers:
  slug=r['slug'];p=site/slug/'index.html';raw=p.read_text();a=pages[p]
  annotated=(slug=='uncensored-private-or-sovereign' and 'data-layout-family="annotated-editorial"' in raw)
  errors.extend(canonical_reader_errors(r,raw))
  errors.extend(forward_reader_artwork_errors(root,r,raw,data['host'],pins))
  require(raw.count('src="/assets/reader-search.js"')==1,
          f'{slug}: shared Search controller missing or duplicated')
  if r['editorialOrder'] >= 67:  # Reader #68 forward; historical metadata remains unchanged.
   descriptions=[attrs.get('content','').strip() for tag,attrs in a.tags
                 if tag=='meta' and attrs.get('name')=='description']
   require(len(descriptions)==1 and len(descriptions[0])>=40,
           f'{slug}: missing or generic page description')
   for other in readers:
    if other['slug']==slug:continue
    other_tags=pages[site/other['slug']/'index.html'].tags
    prior=[attrs.get('content','').strip() for tag,attrs in other_tags
           if tag=='meta' and attrs.get('name')=='description']
    require(not prior or descriptions[0]!=prior[0],
            f'{slug}: copied description from {other["slug"]}')
  authored=(root/'content/readers'/f'{slug}.html').read_text()
  errors.extend(new_reader_canonical_errors(r,authored))
  # A draft PR is the preview vehicle, before the owner can inspect and accept.
  # Only new Readers may defer editorial acceptance; ready PRs and main remain strict.
  if not (draft_pr and slug not in {old['slug'] for old in baseline}):
   errors.extend(validate_editorial_depth(root,r,event_pr=event_pr,require_merged=require_merged,
                                         verify_owner_remote=not local_only))
  timestamp(r['updated'],slug+' updated')
  try:date.fromisoformat(r['published'])
  except ValueError:errors.append(slug+': invalid publication date')
  require(r['published']<=r['updated'][:10],slug+': publication after revision')
  require(r['evidenceState']!='partially corroborated' or any(c['status'] in {'corroborated','partially corroborated'} for c in r['claims']),f'{slug}: aggregate evidence promotion')
  require(r['category'] in CATEGORIES and r['verdict'] in VERDICTS,f'Unknown classification {slug}')
  require(r['architectureImpact'] in {'none','watch','investigate','experiment recommended','change proposed'},f'Architecture impact {slug}')
  require(all(r.get(k) for k in ['overview','whyItMatters','ghostMeshTakeaway','published','updated','source','variant','claims','review']),f'Incomplete Reader {slug}')
  if r['source'].get('kind')=='paper':
   try:validate_paper_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: paper has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: paper has a fabricated media frame')
  elif r['source'].get('kind')=='article':
   try:validate_article_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: article has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: article has a fabricated media frame')
  elif r['source'].get('kind')=='repository':
   try:validate_repository_source(raw,r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   require('mediaAspect' not in r['source'] and 'platform' not in r['source'],f'{slug}: repository has video-only fields')
   require('gm-media-frame' not in raw and 'data-gm-aspect' not in raw,f'{slug}: repository has a fabricated media frame')
  else:
   try:validate_media_source(r['source'])
   except ValueError as exc:errors.append(f'{slug}: {exc}')
   if slug not in {old['slug'] for old in baseline}:errors.extend(source_custody_errors(r))
   aspect=r['source'].get('mediaAspect')
   require(aspect in {'16:9','9:16','1:1','unknown'},f'{slug}: source aspect missing or invalid')
   if annotated:
    require(raw.count('id="video-frame"')==1 and 'id="play-source"' in raw and 'class="source-film"' in raw,
            f'{slug}: annotated opt-in source player missing')
    require('class="source-chapters"' in raw, f'{slug}: annotated source chapters missing')
   elif aspect!='unknown' or r['source'].get('unknownAspectPlayerApproved'):
    require(raw.count('gm-media-frame')==1 and raw.count(f'data-gm-aspect="{aspect}"')==1,f'{slug}: shared source player or aspect missing')
    require('gm-source-layout' in raw or 'class="player gm-media-frame"' in raw or 'class="player-ratio gm-media-frame"' in raw,f'{slug}: source player layout missing')
   else:
    try:validate_link_only_source(raw,r['source']['url'])
    except ValueError as exc:errors.append(f'{slug}: {exc}')
  for problem in chapter_label_errors(raw,r['published']):require(False,f'{slug}: {problem}')
  for marker in (['source-film','independent-evidence','related-thinking'] if annotated else ['at-a-glance','external-evidence','related-thinking']):require(marker in a.ids,f'{slug}: missing {marker}')
  require('data-theme-toggle' in raw and (('id="theme-toggle"' in raw and '<script' in raw) if annotated else '/assets/theme.js' in raw),f'{slug}: theme missing')
  if annotated:
   require(raw.find('class="gm-brief"')<raw.find('id="source-film"'),f'{slug}: brief after source')
  else:
   require(raw.find('id="at-a-glance"')<min([pos for token in ['data-gm-aspect=','id="source"','class="theater"'] if (pos:=raw.find(token))>=0] or [len(raw)]),f'{slug}: brief after source')
  receipt=json.loads((site/slug/'receipt.json').read_text());require(receipt['normalization']['id']==r['id'],f'{slug}: receipt identity')
  refs={x['id']:x for x in r['references']};require(len(refs)==len(r['references']),f'{slug}: duplicate reference IDs')
  require(len({c['id'] for c in r['claims']})==len(r['claims']),f'{slug}: duplicate claim IDs')
  for ref in refs.values():
   require(all(ref.get(k) for k in ['title','author','publisher','url','publicationDate','location','sourceType','independence','evidenceFamily','checkedAt']),f'{slug}: incomplete reference {ref["id"]}')
   require(urlsplit(ref['url']).scheme=='https',f'{slug}: unsafe reference URL')
   timestamp(ref['checkedAt'],slug+' evidence checked')
   value=ref['publicationDate'];precision=ref.get('datePrecision')
   if value=='unknown':require(bool(ref.get('dateNote')),slug+': unknown date needs explanation')
   else:
    pattern={'year':r'\d{4}','month':r'\d{4}-\d{2}','day':r'\d{4}-\d{2}-\d{2}'}.get(precision,'^$')
    require(bool(re.fullmatch(pattern,value)),slug+': date precision mismatch')
    try:date.fromisoformat(value+('-01-01' if precision=='year' else '-01' if precision=='month' else ''))
    except ValueError:errors.append(slug+': invalid source date')
    require(value<=ref['checkedAt'][:len(value)],slug+': source date after check')
  for c in r['claims']:
   require(c['status'] in STATES and all(c.get(k) for k in ['id','proposition','kind','asOf','assessment','limits','sourceLocation']),f'{slug}: incomplete claim {c.get("id")}')
   require(set(c['references']+c['counterevidence'])<=set(refs),f'{slug}: dangling reference')
   require(c['status']=='unverified' or c['references'] or c['counterevidence'],f'{slug}: confirmation from empty evidence')
   try:date.fromisoformat(c['asOf'])
   except ValueError:errors.append(f'{slug}: invalid asOf')
   if c.get('independentSourceCount'):
    families={refs[i]['evidenceFamily'] for i in c['references']};require(c['independentSourceCount']<=len(families),f'{slug}: duplicate independence')
  for edge in r['relationships']:
   require(edge['target'] in ids and edge['target']!=r['id'] and edge['type'] in RELATIONS and bool(edge['reason']) and bool(edge['provenance']),f'{slug}: unqualified relation')
   for link in edge['provenance']:
    u=urlsplit(link);q=site/u.path.strip('/')/'index.html';require(q in pages and (not u.fragment or u.fragment in pages[q].ids),f'{slug}: broken relation provenance {link}')
  require(bool(r.get('relationshipDisposition','').strip()),f'{slug}: missing relation disposition')
  assessment=r.get('relationshipReview') or {}
  try:
   reviewed_value=assessment.get('reviewedAt','')
   if not isinstance(reviewed_value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',reviewed_value):
    raise ValueError('relationship review date must use YYYY-MM-DD')
   reviewed=date.fromisoformat(reviewed_value)
   require(reviewed<=datetime.now(timezone.utc).date(),f'{slug}: future relationship review')
  except (ValueError,TypeError):errors.append(f'{slug}: missing or invalid relationship review date')
  # Historical relationship reviews are snapshots. New catalog additions do not retroactively claim a reviewer inspected later works.
  count=assessment.get('reviewedCatalogSize')
  require(isinstance(count,int) and not isinstance(count,bool) and 1<=count<=len(readers),f'{slug}: impossible relationship review catalog size')
  targets=[edge['target'] for edge in r['relationships']]
  require(len(targets)==len(set(targets)),f'{slug}: duplicate relationship target')
  require(assessment.get('reviewedTargets')==targets,f'{slug}: relationship review targets differ from catalog edges')
  require(assessment.get('decision')==('linked' if targets else 'none'),f'{slug}: relationship review decision does not match edges')
  require(len(str(assessment.get('rationale','')).strip())>=80,f'{slug}: relationship review needs a substantive rationale, including justified none')
  # The 41st published Reader has editorialOrder 40 (zero-based); older snapshots remain valid.
  external=r.get('sharePlaneRelationships',[])
  ext_review=r.get('sharePlaneReview')
  if r['editorialOrder']>=40:
   require(isinstance(ext_review,dict),f'{slug}: missing separate SharePlane Work review')
  if ext_review is not None:
   require(isinstance(ext_review,dict),f'{slug}: invalid SharePlane review')
   if isinstance(ext_review,dict):
    require(ext_review.get('decision')==('linked' if external else 'none'),f'{slug}: SharePlane review mismatch')
    require(len(str(ext_review.get('rationale','')).strip())>=80,f'{slug}: SharePlane review rationale too short')
    try: require(date.fromisoformat(ext_review.get('reviewedAt',''))<=datetime.now(timezone.utc).date(),f'{slug}: SharePlane review date future')
    except (ValueError,TypeError):errors.append(f'{slug}: invalid SharePlane review date')
  seen_external=set()
  for ext in external:
   url=ext.get('url','')
   require((url.startswith('https://shareplane.malott.ai/artifacts/') and url.endswith('/')) or url == 'https://shareplane.malott.ai/tools/token-burn/',f'{slug}: invalid external Work URL')
   require(url not in seen_external,f'{slug}: duplicate external Work URL')
   seen_external.add(url)
   require(ext.get('type') in {'extends','challenges','informs architecture','related topic','foundation','counterpoint','companion'} and len(ext.get('reason',''))>=80,f'{slug}: unqualified external Work relationship')
 # Scan all public files, including unlinked assets and JSON, rather than only HTML.
 for p in root.rglob('*'):
  if '.git' in p.parts or '__pycache__' in p.parts:continue
  if p.is_relative_to(site) and p.is_symlink():
   errors.append(f'Public symlink: {p.relative_to(site)}');continue
  if not p.is_file():continue
  require(p.suffix.lower() not in SOURCE_EXTENSIONS,f'Private source media: {p.relative_to(root)}')
  require(not p.name.lower().startswith(('transcript','captions','subtitles')),f'Private source artifact: {p.relative_to(root)}')
  if p.is_relative_to(site):
   public_path=p.relative_to(site).as_posix()
   require(p.suffix.lower() in PUBLIC_TEXT_EXTENSIONS or public_path in PUBLIC_TEXT_PATHS or public_path in pins,f'Unapproved public file type: {p.relative_to(site)}')
   payload=p.read_bytes()
   if public_path in pins:
    require(hashlib.sha256(payload).hexdigest()==pins[public_path],f'Pinned public asset digest mismatch: {public_path}')
   require(not capture_signature(payload),f'Private source capture signature: {p.relative_to(site)}')
   if p.suffix.lower()=='.jpg' and public_path in pins:
    require(payload.startswith(bytes.fromhex('ffd8ff')) and payload.endswith(bytes.fromhex('ffd9')),f'Invalid pinned JPEG: {public_path}')
    continue
   if p.suffix.lower()=='.png':
    continue
   try:payload.decode('utf-8')
   except UnicodeDecodeError:
    errors.append(f'Non-text public asset: {p.relative_to(site)}');continue
   require(b'\x00' not in payload,f'Binary public asset: {p.relative_to(site)}')
  if p.is_relative_to(site) and (p.suffix in {'.html','.json','.jsonld','.js','.css','.xml'} or p.relative_to(site).as_posix() in pins):
   raw=p.read_text();require(not re.search(r'/Users/|/srv/ghostmesh/|/private/var/|gh[pousr]_[A-Za-z0-9]{20,}|(?:X-Amz-Signature|access_token|client_secret)=',raw),f'Private marker: {p.relative_to(site)}')
   if p.suffix in {'.json','.jsonld'}:
    try:validate_text(json.loads(raw))
    except ValueError:errors.append(f'Em dash JSON: {p.relative_to(site)}')
 home=(site/'index.html').read_text();require(len(re.findall(r'class="[^"]*\bgm-card\b[^"]*"',home))==7,'Homepage must have one feature and six cards')
 library=(site/'readers/index.html').read_text();require(len(re.findall(r'class="[^\"]*\bgm-card\b[^\"]*"',library))==len(readers),'Non-JS archive incomplete')
 sitemap=ET.parse(site/'sitemap.xml');urls=[x.text for x in sitemap.getroot().iter() if x.tag.endswith('loc')]
 try:ET.parse(site/'feed.xml')
 except ET.ParseError:errors.append('Invalid RSS XML')
 expected={data['host']+u for u in ['/','/readers/','/map/','/knowledge/','/scout/','/scout/archive/','/scout/research/','/scout/method/','/scout/essays/']}|{data['host']+record['url'] for record in research['records']}|{data['host']+edition_url(edition) for edition in editions}|{data['host']+'/'+s+'/' for s in slugs}|{data['host']+f'/readers/categories/{i}/' for i in range(6)}
 require(set(urls)==expected and len(urls)==len(expected),'Sitemap drift')
 if root==ROOT:
  for rel,content in projections().items():require((site/rel).read_text()==content,'Generated drift: '+rel)
 return errors
if __name__=='__main__':
 local_only=sys.argv[1:]==['--local']
 if sys.argv[1:] and not local_only:
  print('Usage: python3 scripts/check_site.py [--local]');sys.exit(2)
 if local_only and os.environ.get('GITHUB_ACTIONS')=='true':
  print('FAIL: --local cannot qualify a GitHub Actions release gate');sys.exit(2)
 errors=check(local_only=local_only)
 for e in errors:print('FAIL:',e)
 if errors:sys.exit(1)
 if local_only:
  print('PASS: LOCAL STATIC CHECK ONLY; NOT RELEASE QUALIFIED; remote owner attestations and exact-head merge were NOT verified')
 else:
  print('PASS: all Readers, projections, evidence mapping, relationships, URLs, sitemap, editorial text and public boundary')
