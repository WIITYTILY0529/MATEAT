/* 영어 화면. app.js는 한국어로 그리고, 영어일 때만 화면의 한국어 글을 여기서 바꿉니다.
   1) UI: 화면 문구(MATEAT_Prototype_Stage의 영어 표기를 따르고, 없는 문구는 뜻에 맞게 번역)
   2) RULES: 이름·숫자가 들어가는 문구
   3) 레시피 내용: 서버(/api/translate)가 AI로 번역해 주고, 받을 때까지는 한국어로 보입니다.
   translate="no"인 요소(사용자가 쓴 글 등)는 바꾸지 않습니다. '동작|문구'는 그 data-act·data-go 안에서만 쓰는 번역입니다. */
'use strict';
const I18N = (() => {
  const UI = {
    '육류·수산물': 'Meat & Seafood', '채소·버섯': 'Vegetables & Mushrooms', '계란·콩류·유제품': 'Eggs, Soy & Dairy',
    '곡류·면류': 'Grains & Noodles', '가공·저장식품': 'Processed & Preserved', '양념·소스': 'Seasonings & Sauces',
    '재료를 눌러 수량을 바꿀 수 있어요.': 'Tap an ingredient to change its amount.',
    "AI 예상": "AI estimate",
    "AI 예상 · 준비·손질 포함": "AI estimate · includes prep",
    "시간 안내 ⓘ": "About this time ⓘ",
    "시간 안내": "About this time",
    "시간 안내 닫기": "Close time information",
    "원문 명시": "Stated in source",
    "원문 시간 + AI 예상": "Source time + AI estimate",
    "대기 없음": "No extra wait",
    "출처 미분류": "Source unclassified",
    "이 예상의 가정 보기": "View estimate assumptions",
    "조리 시간은 손질·준비를 포함한 AI 예상이에요. 괄호 속 대기는 조리 시간에 포함되지 않아요.": "Cooking time is an AI estimate including preparation. The wait in parentheses is additional.",
    "별도 시간은 조리 시간에 포함되지 않아요. 여러 대기는 항목별 합산이며, 동시에 진행하면 실제 소요는 달라질 수 있어요.": "Extra waits are separate from cooking time. The total adds each wait, so the actual time may vary if waits overlap.",
    "조리 시간은 손질·준비를 포함한 AI 예상이에요. 별도 시간은 조리 시간에 포함되지 않으며, 대기 항목별 합산이에요. 동시에 진행하면 실제 소요는 달라질 수 있어요.": "Cooking time is an AI estimate that includes prep. Extra waits are listed separately and added together. The actual time may vary if waits overlap.",
    "한 김 식히기": "Let it cool slightly",
    "원문 명시 구분은 저장된 추출 단계 기준이며, 실제 조리 시간의 정확성을 보증하지 않아요. 이 예상값으로 타이머를 자동 설정하지 않아요.": "Source labels refer to stored extracted steps, not verified cooking accuracy. Estimates do not automatically set timers.",
    "뜸": "Resting",
    "양념장 식힘": "Sauce cooling",
    "무채 절임": "Radish salting",
    "당면 불림": "Noodle soaking",
    "닭 핏물 빼기": "Chicken soaking",
    '원문 대체재 · 냉장고 보유': 'Original substitute · in My Fridge',
    '그 외 원문 후보': 'Other options from the source', '냉장고 대체 후보': 'Substitute candidates from My Fridge',
    '조리 용도': 'Cooking role', '대체 분량은 확인이 필요해요.': 'Confirm the amount before substituting.',
    '별점': 'Rating', '리뷰 수': 'Reviews', '블로거 AI 인용수': 'Blogger AI citations', '미확인': 'Unknown',
    '질문을 확인하고 있어요': 'Checking your question', '내 냉장고 재료와 비교하고 있어요': 'Checking the ingredients in My Fridge',
    '대체재를 찾고 있어요': 'Looking for substitutes', '레시피의 조리 단계를 확인하고 있어요': 'Checking the recipe steps',
    '답변을 정리하고 있어요': 'Putting the answer together', '채팅 응답이 중간에 끊겼어요. 다시 시도해 주세요.': 'The chat response was interrupted. Please try again.',
    // 공통
    '내 냉장고': 'My Fridge', '음성으로 입력': 'Speak instead of typing', '말로 하기': 'Speak', '듣고 있어요… 말해 주세요': 'Listening… go ahead', '“다음 단계”, “3단계로”, “5분 타이머”라고 말하거나 궁금한 점을 물어보세요.': 'Say “next step”, “go to step 3” or “5 minute timer”, or ask a question.', '타이머': 'Timer', '타이머 끄기': 'Stop Timer', '타이머가 없어요.': 'No timer is running.', '타이머를 껐어요.': 'Timer stopped.', '타이머가 끝났어요!': 'Time is up!', '시간을 같이 말해 주세요. 예: 5분 타이머': 'Say how long too, like “5 minute timer”.', '가장 느린 속도예요.': 'This is the slowest speed.', '가장 빠른 속도예요.': 'This is the fastest speed.', '내가 한 말': 'You said', '답': 'Answer', '답을 찾고 있어요…': 'Finding an answer…', '조리 화면에 레시피 카드를 보여 드렸어요.': 'I put the recipe cards on the cooking screen.', '답을 찾지 못했어요. 다르게 물어봐 주세요.': 'I could not find an answer. Try asking another way.', '마지막 단계예요. 다 만들었으면 요리 완료를 눌러 주세요.': 'This is the last step. Tap Finish Cooking when you are done.', '첫 번째 단계예요.': 'This is the first step.', '포털 화면 안에서는 마이크가 막힐 수 있어요. 새 창에서 열면 음성 입력을 쓸 수 있어요(처음 화면부터 다시 시작할 수 있어요).': 'The portal may block the microphone. Open the app in a new window to use voice input (it may start over from the first screen).', '아이폰의 Chrome·Firefox·Edge에서는 음성 인식이 안 될 수 있어요. Safari에서 열어 주세요.': 'Voice input may not work in Chrome, Firefox or Edge on iPhone. Please open the app in Safari.', '마이크가 막혀 있어요. 주소창 왼쪽의 사이트 설정에서 마이크를 허용한 뒤 다시 눌러 주세요.': 'The microphone is blocked. Allow it in the site settings next to the address bar, then tap again.', '마이크를 찾지 못했어요. 마이크가 연결돼 있는지 확인해 주세요.': 'No microphone was found. Check that one is connected.', '이 브라우저에서는 음성 인식 서비스를 쓸 수 없어요. 다른 브라우저에서 열거나 글로 입력해 주세요.': 'Speech recognition is not available in this browser. Try another browser or type instead.', '새 창에서 열기': 'Open in New Window', '켜 두는 동안 말소리가 음성 인식을 위해 MATEat 서버를 거쳐 음성 인식 서비스(Groq)로 전송돼요. 그동안 화면은 꺼지지 않아요.': 'While this is on, your speech goes through the MATEat server to a speech recognition service (Groq), and the screen stays on.', '서버 음성 인식을 쓸 수 없어요. 불러서 말하기를 다시 켜 주세요.': 'Server speech recognition is unavailable. Please turn hands-free on again.', '켜 두는 동안 주변 소리가 음성 인식을 위해 브라우저의 음성 인식 서버(Chrome은 Google)로 전송돼요. 그동안 화면은 꺼지지 않아요.': 'While this is on, nearby sound is sent to your browser’s speech service (Google in Chrome) to be recognized, and the screen stays on.', '켜기': 'Turn On', '불러서 말하기 켜기': 'Turn On Hands-free', '불러서 말하기 끄기': 'Turn Off Hands-free', '켜 두면 “메이트잇아, 다음 단계”처럼 불러서 말할 수 있어요.': 'Turn this on to say things like “Hey MATEat, next step” without touching the screen.', '듣고 있어요 · 말씀하세요': 'Listening · go ahead', '듣고 있어요 · 이어서 말씀하세요': 'Listening · go on', '들은 말': 'Heard', '지금은 듣지 못해요 · 아래를 탭하면 다시 들어요': 'Not listening now · tap below to listen again', '탭해서 계속 듣기': 'Tap to Keep Listening', '아이폰은 대답을 들은 뒤 한 번 눌러야 다시 들을 수 있어요': 'On iPhone, tap once after each reply to listen again', '안내 음성이 나오지 않아 멈췄어요. 자막을 봐 주세요.': 'The voice guide did not play, so it stopped. Please read the captions.', '듣고 있어요 · “메이트잇아”라고 불러 주세요': 'Listening · say “Hey MATEat”', '듣기를 준비하고 있어요…': 'Getting ready to listen…', '지금은 듣지 않아요 · 안내가 끝나면 다시 들어요': 'Not listening now · I will listen again after speaking', '네, 말씀하세요': 'Yes?', '불러서 말하기를 껐어요.': 'Hands-free is off.', '닫기': 'Close', '말소리를 듣지 못했어요. 다시 눌러 말해 주세요.': 'I did not hear anything. Tap and speak again.', '음성을 알아듣지 못했어요. 다시 눌러 말해 주세요.': 'I could not understand that. Tap and speak again.', '요리 노트': 'Cooking Notes', '프로필': 'Profile', '메인 메뉴': 'Main menu', '뒤로': 'Back', '보내기': 'Send', '저장': 'Save', '취소': 'Cancel', '추가': 'Add', '수정': 'Edit', '완료': 'Done', '돌아가기': 'Back', '홈으로': 'Go Home', '검색': 'Search', '요리': 'Cook', '나중에': 'Not Now', '없음': 'missing', 'nonev|없음': 'None', '빼기': 'Remove', '기타': 'Other', '언어': 'Language',
    '로그인이 필요해요': 'Please log in', '로그인하러 가기': 'Go to login', '불러오는 중': 'Loading', '다시 불러오기': 'Reload', 'MATEat · 나의 주방': 'MATEat · My Kitchen', '한국어·영어 바꾸기': 'Switch between Korean and English',
    '서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.': 'Cannot reach the server. Please try again shortly.', '요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.': 'Something went wrong. Please try again shortly.', '언어를 계정에 저장하지 못했어요. 이 기기에는 저장됐어요.': 'Could not save the language to your account. It is saved on this device.',
    // 홈·추천
    '레시피를 검색하거나 무엇이든 물어보세요': 'Search for a recipe or ask me anything', '네이버 메이트 데이터로 맞춤 답변을 받아 보세요.': 'Get personalized answers based on Naver Mate data.', '내 냉장고 사용': 'Use My Fridge', '이전 대화 이어 보기': 'Continue your last chat', 'A2|추천 레시피': 'Trending recipes', '추천 레시피': 'Trending Recipes', '당신을 위한 추천': 'Curated for you',
    '프로필, 요리 취향, 찜한 요리, 냉장고와 네이버 공감 수를 바탕으로 골랐어요.': 'Picked for you from your profile, tastes, saved dishes, fridge and Naver likes.', '네이버 공감 수를 바탕으로 골랐어요. 로그인하면 내 취향에 맞춰 드려요.': 'Picked from Naver likes. Log in to match your tastes.', '내 프로필 적용:': 'Filtered by your profile:', '레시피를 불러오지 못했어요': 'Could not load recipes', '추천 레시피를 가져오고 있어요.': 'Getting your recommendations.', '조건에 맞는 레시피가 없어요': 'No recipes match yet', '프로필 조건과 재료 정보에 맞는 추천이 없어요.': 'No recommendation matches your profile and the available ingredient information.', '프로필 설정': 'Profile Settings', 'C2|프로필 설정': 'Edit Profile Settings', '성분 확인 필요': 'Check ingredients', '좋아하는 음식이에요': 'One of your favorite foods', '찜한 요리': 'Saved Dishes', 'askRecipe|찜한 요리': 'In your saved dishes', '네이버 블로그 레시피': 'Naver Blog recipe', '시간 미확인': 'Time unknown',
    // 대화·조리 카드
    '이어서 물어보세요': 'Ask a follow-up', '궁금한 요리를 물어보세요.': 'Ask about any dish you like.', '네이버 메이트 레시피 데이터': 'Naver Mate recipe data', '내 냉장고와 비교': 'matched to My Fridge', '레시피를 찾고 있어요': 'Looking for recipes', '다시 보내기': 'Try again', '변경 적용': 'Apply changes', '도구 호출 한도에 도달해 지금까지 찾은 결과로 답했어요.': 'Reached the search limit, so this answer uses what was found so far.', '응답이 길어져 중간 결과만 보여 드려요. 다시 물어봐 주세요.': 'The answer took too long, so only partial results are shown. Please ask again.', '냉장고가 비어 있어요.': 'Your fridge is empty.', '필수 재료가 모두 충분해요.': 'You have enough of every required ingredient.', '원문의 대체재': 'Substitute from the original recipe', '같은 메뉴의 대체재': 'Substitute from the same dish', '이 재료 없이 만드는 레시피': 'Recipe without this ingredient', '레시피 보기': 'View Recipe', '조건에 맞는 레시피를 찾지 못했어요.': 'No matching recipes found.', '결과를 찾지 못했어요. 다르게 물어봐 주세요.': 'No results found. Try asking another way.', '검색 결과 더 보기': 'Show more results',
    '조리 카드 보기': 'View Recipe Card', '조리카드 접기': 'Collapse Recipe Card', '이 레시피 선택': 'Select This Recipe', '도구': 'Tools', '재료': 'Ingredients', '조리 순서': 'Method', '부족한 재료': 'Missing', '선택 재료': 'Optional', '빼고 만들기': 'Skipped', '✓ 대체': '✓ Substituted', '✓ 냉장고에 있어요': '✓ In My Fridge', '! 부족해요': '! Missing', '(선택)': '(optional)', '선택': 'optional', '네이버에서 사기': 'Shop on Naver', '눌러서 네이버 쇼핑에서 찾아보세요.': 'Tap to find it on Naver Shopping.', '빼고 만들어도 되는 재료예요.': 'The dish still works without it.', '원문 링크가 없어요': 'Original recipe link not available', '네이버 블로그': 'Naver Blog', '네이버 메이트': 'Naver Mate', '출처:': 'Source:', '내 알레르기·식단에 맞지 않아요': 'Does not fit your allergies or diet', '성분 확인이 필요해요': 'Please check the ingredients', '재료 이름으로 판단했어요. 제품 성분표와 원문을 꼭 확인하세요.': 'Judged by ingredient names. Always check product labels and the original recipe.', 'AI로 번역했어요. 알레르기 성분은 원문을 꼭 확인하세요.': 'Translated by AI. Always check allergens in the original recipe.', '분류되지 않은 재료': 'unclassified ingredient', '등록한 알레르기 성분 확인 필요': 'check for your registered allergens', '육류': 'meat', '해산물': 'seafood', '유제품': 'dairy', '계란': 'egg', '글루텐': 'gluten', '견과류': 'nuts', '꿀': 'honey', '필요량 확인': 'check the amount needed', '가 내 냉장고에 충분해요.': ' ingredients are in My Fridge.',
    // 요리
    '냉장고 재료로 만들 수 있어요': 'Fits your fridge', '오늘의 레시피': "Today's recipe", '시간': 'Time', '난이도': 'Difficulty', '분량': 'Serves', '요리 시작하기': 'View Full Recipe', '재료 준비': 'Prep', '현재 단계': 'CURRENT STEP', '이전': 'Previous', '다음 단계': 'Next Step', '이전 단계': 'Previous Step', '요리 완료': 'Finish Cooking', '보이스 메이트 켜기': 'Enable Voice Mate', '보이스 메이트': 'Voice Mate', '조리 중 궁금한 점을 물어보세요': 'Ask a question while you cook', '자막': 'Caption', '계속': 'Resume', '일시정지': 'Pause', '다시 듣기': 'Replay', 'vst|일시정지': 'Paused', '읽는 중…': 'Speaking…', '다 읽었어요': 'Finished', '이 기기에 맞는 음성이 없어 자막만 보여 드려요': 'No voice for this language on this device. Showing captions only.', '지금 만들고 있는 레시피예요.': 'You are already cooking this recipe.',
    '잘 먹겠습니다!': 'Enjoy your meal!', '찜한 요리에 추가할까요?': 'Add to Saved Dishes?', '찜한 요리에 추가': 'Add to Saved Dishes', '요리 노트 보기': 'View Cooking Notes', '요리가 완성됐어요!': 'Your meal is ready!', '이 레시피는 어땠나요?': 'How was this recipe?', '다음에 참고할 메모를 남겨 보세요': 'Tell us what you think', '메모': 'Feedback', '나의 요리 노트에 저장할까요?': 'Save this recipe to My Cooking Notes?', '레시피 저장': 'Save Recipe', '저장 안 함': 'Not Now', '로그인하면 요리 노트에 저장하고 요리 횟수를 기록할 수 있어요.': 'Log in to save recipes and track how often you cook them.', '냉장고 재료 업데이트': 'Ingredient Consumption Update', '쓴 재료를 누르고 사용량을 적어 주세요. 쓴 만큼 냉장고에서 빠져요.': 'Select the ingredients you used and enter how much. That amount will be removed from My Fridge.', '이 레시피에 쓰인 재료 중 내 냉장고에 있는 재료가 없어요.': 'None of the ingredients in this recipe are in My Fridge.', '전부': 'All', '사용량을 적어 주세요': 'Enter how much you used', '다 써서 냉장고에서 빠져요': 'All used. It will be removed from My Fridge', '찜한 요리에 추가했어요': 'Added to Saved Dishes', '요리 노트에서 언제든 ☆를 눌러 추가할 수 있어요': 'You can tap ☆ in the Cooking Notes anytime to add it',
    // 냉장고
    '목록 보기': 'List view', '선반 보기': 'Shelf view', '냉장고에 재료가 없어요.': 'Your fridge is empty.',
    '정렬': 'Sort', '이름순': 'Name', '소비기한순': 'Use-by date', '최근 등록순': 'Newest first',
    '소비기한 (선택)': 'Use-by date (optional)', '빈 카테고리': 'Empty categories', '확인 예정일': 'Review date', '보관 상태를 확인하고, 포장에 소비기한이 있으면 입력해 주세요.': 'Check how the ingredient is stored and enter the use-by date if it is on the package.', '기한 미등록': 'No date',
    '오늘': 'Today', '기한 지남': 'Date passed', '임박 재료만': 'Use soon only',
    '소비기한이 임박한 재료가 없어요.': 'No ingredients are due soon.',
    '이 재료로 요리 찾기': 'Find recipes with this ingredient', '이 재료를 포함한 레시피': 'Recipes with this ingredient', '해제': 'Clear',
    '필요한 조리 도구': 'Tools you’ll need', '인분 줄이기': 'Decrease servings', '인분 늘리기': 'Increase servings',
    '장바구니': 'Cart', '장바구니에 담았어요.': 'Added to your cart.',
    '+ 담기': '+ Add', '부족한 재료 한 번에 담기': 'Add all missing ingredients', '필요량 확인': 'Check amount needed',
    '보유': 'In fridge', '필요': 'Needed',
    '구매': 'Buy', '삭제': 'Delete', '장바구니가 비어 있어요.': 'Your cart is empty.',
    '전체 선택': 'Select all', '일괄 구매': 'Buy selected', '구매할 재료': 'Ingredients to buy',
    '구매 완료': 'Mark purchased', '구매한 재료': 'Purchased ingredient', '구매 수량': 'Quantity purchased',
    '구매 완료 창 닫기': 'Close purchase confirmation', '구매할 재료가 없어요.': 'No ingredients left to buy.',
    '실제로 구매한 재료와 수량을 확인해 주세요.': 'Confirm the ingredient and quantity you bought.',
    '재료 선택': 'Choose an ingredient', '단위 선택': 'Choose a unit', '냉장고에 추가': 'Add to fridge',
    '구매한 재료를 냉장고에 추가했어요.': 'Added the purchased ingredient to your fridge.',
    '냉장고에 추가했어요. 장바구니를 정리하려면 다시 눌러 주세요.': 'Added to your fridge. Try again to remove it from your cart.',
    '냉장고에 추가했어요. 변경된 장바구니 항목은 직접 확인해 주세요.': 'Added to your fridge. Please review the changed cart item.',
    '구매할 재료의 상품이나 검색 결과를 열어 쇼핑몰에서 주문하세요.': 'Open a product or search result to order from the store.',
    '냉장고 재료와 단위가 달라요.': 'The unit differs from your fridge stock.',
    '이번 단계 재료': 'Ingredients for this step', '읽어주는 중': 'Reading aloud', '명령을 듣는 중': 'Listening for a command', '음성 준비 중': 'Preparing audio', '다시 읽기': 'Read again',
    '팩': 'packs', '식단 기록': 'Meal log', '식단 기록 보기': 'View meal log', '식단에 기록하기': 'Log this meal',
    '식단 기록 저장': 'Save meal', '식단 기록이 없어요.': 'No meals logged.', '날짜': 'Date', '끼니': 'Meal',
    '다음 달': 'Next month', '이전 달': 'Previous month', '기록이 많은 날일수록 진하게 표시돼요.': 'Darker days have more meals logged.',
    '이날 식단 기록이 없어요.': 'No meals logged on this day.', '끼니별 통계': 'Meals by time of day',
    '날짜를 선택하면 식단 기록을 볼 수 있어요.': 'Select a date to see your meal log.',
    '완성 사진 (선택)': 'Finished dish photo (optional)', '완성 사진': 'Finished dish photo',
    '아침': 'Breakfast', '점심': 'Lunch', '저녁': 'Dinner', '간식': 'Snack', '달력': 'Calendar', '목록': 'List', '통계': 'Stats', '전체 날짜': 'All dates',
    '나의 요리 노트': 'My Cooking Notes', '만든 요리': 'Cooked Dishes', '냉장고 열기': 'Open the fridge', '냉장고를 눌러 안을 확인하세요': "Tap the fridge to see what's inside", '끌어서 선반을 옮기고, 눌러서 수량을 바꾸세요.': 'Drag items to move them between shelves. Tap to change the amount.', '예시 냉장고예요. 로그인하면 내 냉장고가 저장돼요.': 'This is a sample fridge. Log in to save your own.', '냉장고 꾸미기': 'Customize Fridge', '+ 재료 추가': '+ Add Ingredient', '재료 추가': 'Add Ingredient', '새 재료 추가': 'Add New Ingredient', '찾는 재료가 없나요? 직접 입력하기': "Can't find it? Enter it yourself", '재료 이름': 'Enter an ingredient', '예: 무화과': 'e.g. Fig', '수량': 'Amount', '단위': 'Unit', '개': 'pcs', '예: 300': 'e.g. 300', '추천': 'Suggestions', '겉면': 'Exterior', '안쪽': 'Interior', '로고': 'Logo', 'MATEat 로고 스티커': 'MATEat logo sticker', '로고 떼기': 'Remove Logo', '로고 붙이기': 'Add Logo', '색상': 'Colors', '무늬': 'Patterns', '디자인 저장': 'Save Design', '크림': 'Cream', '아이보리': 'Ivory', '세이지': 'Sage', '올리브': 'Olive', '피치': 'Peach', '핑크': 'Pink', '레드': 'Red', '토프': 'Taupe', '단색': 'Solid', '줄무늬': 'Stripes', '물방울': 'Polka Dots', '별': 'Stars', '냉장고 디자인을 저장했어요': 'Fridge design saved',
    '과일': 'Fruits', '채소': 'Vegetables', '유제품·계란': 'Dairy & Eggs', '곡물·면': 'Grains', '양념·기타': 'Seasonings & More', 'cat|육류': 'Meat', 'cat|해산물': 'Seafood', '재료 카테고리': 'Ingredient categories', '이전 카테고리 보기': 'Show previous categories', '다음 카테고리 보기': 'Show more categories',
    // 요리 노트·기록
    '로그인하면 레시피를 저장하고 찜한 요리를 모을 수 있어요.': 'Log in to save recipes and collect saved dishes.', '요리 노트을 가져오고 있어요.': 'Getting your cooking notes.', '방금 저장': 'Just saved', '★ 찜한 요리 해제': '★ Unsave Dish', '☆ 찜한 요리': '☆ Save Dish', '지우기': 'Remove', '아직 찜한 요리가 없어요': 'No saved dishes yet', '아직 만든 요리가 없어요': 'No saved recipes yet', '같은 레시피를 3번 요리하면 추가할지 물어봐요.': 'Cook a recipe 3 times and we will ask to add it.', '요리를 마치고 저장하면 여기에 모여요.': 'Finish a recipe and save it to see it here.', '추천 레시피 보기': 'See Trending Recipes', '나의 기록': 'My History', '검색 기록': 'Search History', '요리 기록': 'Cooking History', '저장한 레시피': 'Saved Recipes', '냉장고 업데이트': 'Fridge Updates', '로그아웃': 'Log Out', 'htab|검색': 'Searches', 'htab|요리': 'Cooked', '기록 종류': 'History type', '기록 지우기': 'Remove from history', '모두 지우기': 'Clear all', '검색 기록이 없어요': 'No searches yet', '검색한 질문이 이 기기에 저장돼요.': 'Your searches are saved on this device.', '요리 기록을 가져오고 있어요.': 'Getting your cooking history.', '아직 요리한 기록이 없어요': 'Nothing cooked yet', '요리를 완료하면 여기에 남아요.': 'Finish a recipe and it will appear here.', '검색 기록을 지웠어요': 'Search history cleared',
    // 프로필
    '로그인하면 냉장고, 요리 노트, 프로필이 계정에 저장돼요.': 'Log in to save your fridge, cooking notes and profile to your account.', '아이디': 'Username', '비밀번호': 'Password', '영문·숫자·_ 3~20자': '3–20 letters, numbers or _', '8자 이상': '8 characters or more', '로그인': 'Log In', '회원가입': 'Sign Up', '로그아웃했어요': 'Logged out', '이름': 'Nickname', '성별': 'Gender', '연령대': 'Age', '가구': 'Household', '요리 경험': 'Cooking Level', '좋아하는 음식': 'Save Dish Foods', '싫어하는 재료': 'Disliked Ingredients', '요리 유형 점수': 'Cuisine Ratings', '식단': 'Diet', '알레르기': 'Allergies', '보유 재료': 'Available Ingredients', '조리 시간': 'Cooking Time', '선호 조리 시간': 'Preferred cooking time', '어떤 요리를 좋아하나요?': 'What kinds of recipes do you enjoy?', '이 재료가 든 레시피는 뒤에 보여 드려요.': 'Recipes with these are shown later.', '좋아하는 유형에 높은 점수를 주세요.': 'Give higher ratings to the cuisines you like.', '맞지 않는 레시피는 추천에서 빠져요. 저탄수는 재료로 판단할 수 없어 챗봇이 참고만 해요.': 'Recipes that do not fit are hidden from your recommendations. Low-carb cannot be judged from ingredients, so the chatbot only takes it into account.', '이 재료가 든 레시피는 추천에서 빠져요. 재료 이름으로 판단하니 제품 성분표를 꼭 확인하세요.': 'Recipes containing these are removed from your recommendations. This is judged by ingredient names, so always check product labels.', '맞는 레시피를 먼저 보여 드려요.': 'Recipes that fit are shown first.', '성별 (선택)': 'Gender (optional)', '연령대 (선택)': 'Age (optional)', '가구 (선택)': 'Household (optional)', '내 냉장고와 연결돼 있어요.': 'Linked to My Fridge.', '내 냉장고 열기': 'Open My Fridge', '예: 덜 짜게, 튀김 요리 제외': 'e.g. less salty, no deep-frying', '직접 추가…': 'Add your own…', 'psave|저장': 'Save changes', '미설정': 'Not set', '이미 추가했어요': 'Already added', '20개까지 고를 수 있어요': 'You can choose up to 20', '20개까지 추가할 수 있어요': 'You can add up to 20', '이름을 입력해 주세요': 'Please enter a name', '프로필을 저장했어요. 추천에 반영돼요.': 'Profile saved. Recommendations updated.',
    '초보': 'Beginner', '중급': 'Intermediate', '고급': 'Advanced', '상관없음': 'Any', '15분 이내': '15 min or less', '30분 이내': '30 min or less', '여성': 'Female', '남성': 'Male', '10대': 'Teens', '60대 이상': '60 or older', '1인': '1 person', '5인 이상': '5 or more', '채식': 'Vegetarian', '비건': 'Vegan', '페스코': 'Pescatarian', '저탄수': 'Low-carb', 'dt|견과류': 'Nuts', 'dt|유제품': 'Dairy', 'dt|계란': 'Eggs', 'dt|해산물': 'Seafood', 'dt|글루텐': 'Gluten', '한식': 'Korean', '양식': 'Western', '중식': 'Chinese', '일식': 'Japanese', '하': 'Easy', '쉬움': 'Easy', '중': 'Medium', '보통': 'Medium', '상': 'Hard', '어려움': 'Hard',
    // 레시피 탐색
    '레시피 탐색': 'Explore Recipes',
    '조건에 맞는 레시피': 'Matching Recipes',
    '메뉴 확인 중': 'Checking recipes',
    '프로필과 요리 취향을 반영해 골랐어요.': 'Selected based on your profile and cooking preferences.',
    '내 냉장고 재료를 더 반영하고, 취향도 함께 고려했어요.': 'Recipes using your fridge ingredients rank higher, along with your preferences.',
    'AI 예상시간은 범위의 최대값 기준이며 별도 대기는 제외해요.': 'The filter uses the upper end of the AI time estimate and excludes extra waiting.',
    '레시피 이름 검색': 'Search by recipe name', '어떤 요리가 생각나세요?': 'What would you like to cook?',
    '검색어 지우기': 'Clear search', '레시피 찾기': 'Find recipes', '요리 카테고리': 'Recipe categories',
    '음식 문화': 'Cuisine', '모든 음식 문화': 'All cuisines', '조리시간': 'Cooking time', '시간 전체': 'Any cooking time',
    '난이도 전체': 'Any difficulty', '냉장고 ON': 'Fridge ON', '냉장고 OFF': 'Fridge OFF',
    '전체': 'All', '밥·죽': 'Rice & Porridge', '면': 'Noodles', '국·탕': 'Soups', '찌개·전골': 'Stews & Hot Pot',
    '볶음': 'Stir-fries', '조림': 'Braised Dishes', '구이': 'Grilled Dishes', '찜·수육': 'Steamed & Boiled Dishes',
    '튀김': 'Fried Dishes', '전·부침': 'Pan-fried Dishes', '절임·김치': 'Pickles & Kimchi', '소스·양념': 'Sauces & Seasonings',
    '무침·샐러드': 'Seasoned Dishes & Salads', '빵·디저트': 'Bread & Desserts', '음료': 'Drinks', '미분류': 'Uncategorized',
    '선택한 요리': 'Selected', '동남아식': 'Southeast Asian', '남아시아식': 'South Asian',
    '중동·지중해식': 'Middle Eastern & Mediterranean', '중남미식': 'Latin American', '퓨전': 'Fusion',
    '레시피를 불러오는 중': 'Loading recipes', '목록을 갱신하고 있어요.': 'Updating the list.',
    '메뉴 목록을 가져오고 있어요. 카테고리와 필터는 바로 선택할 수 있어요.': 'Loading recipes. You can choose categories and filters now.',
    '카테고리나 필터를 바꿔보세요.': 'Try a different category or filter.',
    '필터 초기화': 'Reset filters', '레시피 더 보기': 'Show more recipes',
    '최근 채팅': 'Recent chats', '최근 채팅 닫기': 'Close recent chats', '새 채팅': 'New chat',
    '최근 대화 목록': 'Recent conversations', '대화를 불러오고 있어요.': 'Loading conversations.',
    '아직 채팅이 없어요': 'No chats yet', '새 채팅으로 요리 이야기를 시작해 보세요.': 'Start a new chat to talk about cooking.',
    '이전 대화 더 보기': 'Show older conversations', '내 계정의 대화만 저장하고 불러와요.': 'Only conversations from your account are shown.',
    '체험 대화는 임시 저장되며 서버 재시작 시 사라져요.': 'Demo conversations are temporary and clear when the server restarts.',
    // 자주 쓰는 요리·재료
    '김치찌개': 'Kimchi Stew', '비빔밥': 'Bibimbap', '볶음밥': 'Fried Rice', '불고기': 'Bulgogi', '파스타': 'Pasta', '디저트': 'Dessert', '고수': 'Cilantro', '사과': 'Apple', '복숭아': 'Peach', '오렌지': 'Orange', '귤': 'Tangerine', '포도': 'Grape', '레몬': 'Lemon', '블루베리': 'Blueberry', '딸기': 'Strawberry', '바나나': 'Banana', '배': 'Pear', '당근': 'Carrot', '양배추': 'Cabbage', '브로콜리': 'Broccoli', '양파': 'Onion', '감자': 'Potato', '토마토': 'Tomato', '오이': 'Cucumber', '마늘': 'Garlic', '버섯': 'Mushroom', '파프리카': 'Bell Pepper', '가지': 'Eggplant', '대파': 'Green Onion', '쪽파': 'Scallion', '애호박': 'Korean Zucchini', '숙주': 'Mung Bean Sprouts', '소고기': 'Beef', '돼지고기': 'Pork', '닭고기': 'Chicken', '소시지': 'Sausage', '스팸': 'Spam', '햄': 'Ham', '베이컨': 'Bacon', '오리고기': 'Duck', '우유': 'Milk', '치즈': 'Cheese', '요거트': 'Yogurt', '버터': 'Butter', '생크림': 'Cream', '새우': 'Shrimp', '연어': 'Salmon', '오징어': 'Squid', '참치': 'Tuna', '명란젓': 'Salted Pollock Roe', '어묵': 'Fish Cake', '조개': 'Clam', '김': 'Dried Seaweed', '밥': 'Rice', '라면': 'Ramyeon', '식빵': 'Bread', '가래떡': 'Rice Cake Sticks', '소면': 'Thin Wheat Noodles', '박력분': 'Cake Flour', '김치': 'Kimchi', '두부': 'Tofu', '간장': 'Soy Sauce', '고추장': 'Gochujang', '된장': 'Doenjang', '참기름': 'Sesame Oil', '식용유': 'Cooking Oil', '설탕': 'Sugar', '고춧가루': 'Red Pepper Powder', '올리브오일': 'Olive Oil', 'item|계란': 'Egg', 'addPick|계란': 'Egg',
    // 서버가 알려 주는 오류
    '요청한 자료를 찾을 수 없습니다.': 'The requested item was not found.', '없는 경로입니다.': 'That page does not exist.', '같은 화면에서 요청해 주세요.': 'Please make the request from this app.', 'JSON 요청이 필요합니다.': 'Invalid request.', 'JSON 객체가 필요합니다.': 'Invalid request.', '요청 크기를 확인해 주세요.': 'The request is too large.', '요청 JSON을 읽을 수 없습니다.': 'Invalid request.', '서버 내부 오류가 발생했습니다.': 'A server error occurred.', '요리 노트는 로그인한 뒤 쓸 수 있어요.': 'Log in to use the Cooking Notes.', '요청 형식을 확인해 주세요.': 'Invalid request.', '로그인한 뒤 저장할 수 있어요.': 'Log in to save.', '냉장고 디자인을 확인해 주세요.': 'Please check the fridge design.', '냉장고 배치를 확인해 주세요.': 'Please check the fridge layout.', '요리 노트 변경 요청을 확인해 주세요.': 'Could not update the Cooking Notes.', '변경 요청 형식을 확인해 주세요.': 'Invalid request.', '레시피를 찾을 수 없습니다.': 'Recipe not found.', '재고 버전과 선택한 재료를 확인해 주세요.': 'Please check the selected ingredients.', '사용한 재료를 확인해 주세요.': 'Please check the ingredients you used.', '별점은 1~5점으로 입력해 주세요.': 'Ratings must be 1 to 5 stars.', '메모는 200자까지 입력할 수 있어요.': 'Feedback can be up to 200 characters.', '냉장고가 변경됐어요. 목록을 다시 불러와 확인해 주세요.': 'Your fridge has changed. Please reload and check again.', '이 레시피와 연결된 냉장고 재료만 바꿀 수 있습니다.': 'Only fridge items used in this recipe can be changed.', '냉장고 변경 확인 요청을 다시 확인해 주세요.': 'Please check the fridge change again.', '언어를 확인해 주세요.': 'Please check the language.', '번역 요청을 확인해 주세요.': 'Invalid translation request.', '한국어로 옮기지 못했어요. 다르게 입력해 주세요.': 'Could not understand that. Please try other words.', '질문을 입력해 주세요.': 'Please enter a question.', '선택한 레시피를 찾을 수 없습니다.': 'The selected recipe was not found.', '조리 단계를 확인해 주세요.': 'Please check the cooking step.', '여러 변경을 한 번에 확인할 수 있도록 냉장고 변경 내용을 다시 알려 주세요.': 'Please tell me all the fridge changes again in one message.', '검색 결과를 다시 요청해 주세요.': 'Please search again.', '검색 결과 위치를 다시 확인해 주세요.': 'Please search again.', '이 검색 결과는 만료됐어요. 다시 검색해 주세요.': 'These results have expired. Please search again.', '프로필 조건이 바뀌었어요. 다시 검색해 주세요.': 'Your profile has changed. Please search again.', '더 보여드릴 레시피가 없어요.': 'There are no more recipes to show.', '레시피 목록이 바뀌었어요. 다시 검색해 주세요.': 'The recipe list has changed. Please search again.', '이 요청은 만료됐어요. 냉장고 변경을 다시 요청해 주세요.': 'This request has expired. Please ask for the fridge change again.', '현재 냉장고와 같아요. 바꿀 내용이 없어요.': 'Your fridge already matches. Nothing to change.', '확인할 변경안이 없어요. 냉장고 변경을 다시 요청해 주세요.': 'There is no change to confirm. Please ask again.', '냉장고 재고가 바뀌었어요. 변경을 다시 요청해 주세요.': 'Your fridge has changed. Please ask for the change again.', '냉장고 변경을 적용했어요.': 'Fridge changes applied.', '냉장고 변경을 취소했어요.': 'Fridge changes canceled.', '요리 유형별 선호도는 1~5점으로 입력해 주세요.': 'Cuisine ratings must be 1 to 5.', '재고 변경 요청 형식을 확인해 주세요.': 'Invalid request.', '재료 이름을 입력해 주세요. 최대 100자입니다.': 'Enter an ingredient name of up to 100 characters.', '지원하지 않는 재고 변경입니다.': 'That fridge change is not supported.', '수량은 0보다 큰 숫자로 입력해 주세요.': 'The amount must be a number above 0.', '단위는 kg, g, ml, L, 개 중에서 골라 주세요.': 'Choose a unit: kg, g, ml, L or pcs.', '프로필 형식을 확인해 주세요.': 'Please check your profile.', '이름은 24자까지 입력할 수 있어요.': 'The nickname can be up to 24 characters.', '기타은 140자까지 입력할 수 있어요.': 'Other can be up to 140 characters.', '이름을 입력해 주세요.': 'Please enter a name.', '프로필에서 고를 수 없는 값이 있어요.': 'Your profile has a value that cannot be chosen.', '식단은 목록에서 골라 주세요.': 'Please choose a diet from the list.', '알레르기는 30자 이내로 20개까지 입력할 수 있어요.': 'Up to 20 allergies of 30 characters each.', '좋아하는 음식은(는) 30자 이내 항목 20개까지 입력해 주세요.': 'Up to 20 favorite foods of 30 characters each.', '싫어하는 재료은(는) 30자 이내 항목 20개까지 입력해 주세요.': 'Up to 20 disliked ingredients of 30 characters each.', '아이디는 영문 소문자·숫자·밑줄(_) 3~20자로 입력해 주세요.': 'The username must be 3–20 lowercase letters, numbers or _.', '비밀번호는 8~72자로 입력해 주세요.': 'The password must be 8–72 characters.', 'Supabase에 연결하지 못했습니다.': 'Could not connect to the database.', 'Supabase 응답 형식을 확인해 주세요.': 'The database sent an unexpected response.', 'Supabase 레시피 ID가 없거나 중복됐습니다.': 'The recipe data has a missing or duplicate ID.', '아이디 또는 비밀번호가 맞지 않아요.': 'Wrong username or password.', '이미 사용 중인 아이디예요.': 'That username is already taken.', '비밀번호가 너무 쉬워요. 더 길거나 복잡하게 정해 주세요.': 'That password is too weak. Make it longer or more complex.', 'Supabase에서 이메일 확인(Confirm email)을 꺼야 로그인할 수 있어요.': 'Login is unavailable until Confirm email is turned off in Supabase.', '지금은 회원가입을 받지 않아요.': 'Sign-up is closed right now.', '요청이 많아요. 잠시 후 다시 시도해 주세요.': 'Too many requests. Please try again shortly.', '로그인이 만료됐어요. 다시 로그인해 주세요.': 'Your login has expired. Please log in again.', '로그인이 필요합니다.': 'Please log in.', '냉장고에는 재료를 200개까지 저장할 수 있어요.': 'The fridge can hold up to 200 ingredients.', '외부 API에 연결하지 못했습니다.': 'Could not connect to the AI service.', '외부 API가 빈 응답을 반환했습니다.': 'The AI service returned an empty response.', '외부 API의 URL 또는 응답 형식을 확인해 주세요.': 'The AI service sent an unexpected response.',
  };
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const pcs = n => `${n} ${n === '1' ? 'pc' : 'pcs'}`, amt = s => s.replace(/([\d.]+)개/g, (_, n) => pcs(n));
  const dur = x => x.split(' ').map(p => { const m = /^(\d+)(시간|분|초)$/.exec(p); return m ? `${m[1]} ${{ 시간: 'hour', 분: 'minute', 초: 'second' }[m[2]]}${m[1] === '1' ? '' : 's'}` : p; }).join(' ');
  const times = n => n === '1' ? 'once' : n === '2' ? 'twice' : `${n} times`;
  // [정규식, (이름 번역 함수, ...묶음) => 영어]. 이름 번역 함수는 아직 번역이 없으면 한국어를 돌려줍니다.
  const N = '([\\d.]+)', RULES = [
    ['^(밥·죽|면|국·탕|찌개·전골|볶음|조림|구이|찜·수육|튀김|전·부침|절임·김치|소스·양념|무침·샐러드|빵·디저트|음료|기타|미분류|선택한 요리) 레시피$', (t, category) => `${t(category)} recipes`],
    ['^레시피 ([0-9,]+)개$', (t, count) => `${count} ${count === '1' ? 'recipe' : 'recipes'}`],
    ['^([0-9]+)분 이내$', (t, minutes) => `${minutes} min or less`],
    ['^재료 ([0-9]+)/([0-9]+)개 있어요$', (t, have, total) => `${have} of ${total} ingredients on hand`],
    ['^(.+) 찜한 요리 (추가|해제)$', (t, name, action) => action === '추가' ? `Save ${t(name)}` : `Remove ${t(name)} from saved dishes`],

    ['^(?=.*초)((?:[0-9]+분(?: [0-9]+초)?|[0-9]+초)(?:~(?:[0-9]+분(?: [0-9]+초)?|[0-9]+초))?)$', (t, duration) => duration.split('~').map(dur).join('–')],
    ['^별도: (.+)$', (t, duration) => `Extra wait: ${t(duration)}`],
    ['^예상 (.+초(?:~[0-9]+분)?)$', (t, duration) => `Est. ${t(duration)}`],
    ['^(.+초) 이상$', (t, duration) => `${t(duration)} or longer`],
    ['^([0-9]+)~([0-9]+)분$', (t, lo, hi) => `${lo}–${hi} min`],
    ['^(.+) · 질문 ([0-9]+)개$', (t, date, count) => `${t(date)} · ${count} ${count === '1' ? 'question' : 'questions'}`],
    ['^([0-9]+)년 ([0-9]+)월 ([0-9]+)일$', (t, y, m, d) => new Intl.DateTimeFormat('en', {year:'numeric',month:'short',day:'numeric',timeZone:'UTC'}).format(new Date(Date.UTC(+y,+m-1,+d)))],

    [`^예상 ${N}(?:~${N})?분$`, (t,a,b) => `Est. ${a}${b ? '–'+b : ''} min`],
    ['^\\((.+) 별도\\)$', (t,x) => `(${x.split(' · ').map(t).join(' · ')} extra)`],
    [`^${N}개$`, (t, n) => pcs(n)], [`^${N}개 → 선택$`, (t, n) => `${pcs(n)} → choose`], ['^(.+) → 선택$', (t, u) => `${u} → choose`],
    [`^${N}분$`, (t, n) => `${n} min`], [`^${N}분 이상$`, (t, n) => `${n}+ min`], [`^${N}단계$`, (t, n) => `Step ${n}`], ['^(\\d+)점$', (t, n) => n], ['^(\\S+) (\\d)점$', (t, c, n) => `${t(c)} ${n}`],
    ['^(\\d)0대$', (t, n) => `${n}0s`], ['^(\\d)인$', (t, n) => `${n} people`], ['^(\\d)인 가구$', (t, n) => n === '1' ? 'Living alone' : `Household of ${n}`], ['^5인 이상 가구$', () => 'Household of 5 or more'], ['^요리 (초보|중급|고급)$', (t, x) => `${t(x)} cook`],
    [`^(.{1,20}) ${N}(?:~${N})?분$`, (t, x, a, b) => `${t(x)} ${a}${b ? `–${b}` : ''} min`],
    ['^난이도 (.+)$', (t, d) => t(d)], ['^STEP (\\d+) / (\\d+)$', (t, a, b) => `STEP ${a} OF ${b}`],
    ['^(\\d{4})년 (\\d+)월 (\\d+)일$', (t, y, m, d) => `${MON[m - 1]} ${d}, ${y}`], ['^(\\d{4})년 (\\d+)월 (\\d+)일 저장$', (t, y, m, d) => `Saved ${MON[m - 1]} ${d}, ${y}`], ['^(\\d+)번 요리$', (t, n) => `Cooked ${times(n)}`], ['^(\\d+)번째 요리$', (t, n) => `Cooked ${times(n)}`],
    ['^(.{1,30}) 제외$', (t, x) => `No ${t(x).toLowerCase()}`], ['^(15|30)분 이내 우선$', (t, n) => `${n} min or less first`], ['^내 냉장고: (ON|OFF)$', (t, x) => `Use My Fridge: ${x}`],
    ['^내 냉장고 재료 (\\d+)/(\\d+)$', (t, a, b) => `${a} of ${b} in your fridge`], ['^선호하는 (.+)$', (t, x) => `You like ${t(x)}`], ['^(15|30)분 이내로 만들어요$', (t, n) => `Ready in ${n} min or less`], ['^네이버 공감 (\\d+)$', (t, n) => `${n} likes on Naver`],
    ['^(\\d+)개 중 (\\d+)개 충족$', (t, a, b) => `${b} of ${a} ingredients covered`], ['^(\\d+)개 중 (\\d+)개$', (t, a, b) => `${b} of ${a}`], ['^조건에 맞는 레시피 (\\d+)개 중 (\\d+)개를 보여드려요\\.$', (t, a, b) => `Showing ${b} of ${a} matching recipes.`],
    ['^냉장고 재료 (\\d+) / (\\d+)$', (t, a, b) => `${a} of ${b} ingredients in My Fridge`], ['^원문에서 (.+?)(?:으로|로) 바꿔도 된다고 해요\\.$', (t, x) => `The original recipe says you can use ${t(x)} instead.`], ['^(.{1,40}?)(?:으로|로) 대체$', (t, x) => `Use ${t(x)}`], ['^(.{1,40}) 빼기$', (t, x) => `Skip ${t(x)}`], ['^(.*)\\((.{1,40}) 대신\\)$', (t, a, x) => `${a.trim() ? t(a.trim()) + ' ' : ''}(instead of ${t(x)})`], ['^(.{1,40}?)(?:으로|로) 바꿨어요$', (t, x) => `Switched to ${t(x)}`],
    ['^(.{1,40}) 만드는 법 알려줘$', (t, x) => `How do I make ${t(x)}?`], ['^네이버 쇼핑에서 (.+) 찾기$', (t, x) => `Find ${t(x)} on Naver Shopping`], ['^출처: ?(.+)$', (t, x) => `Source: ${t(x)}`],
    ['^(.{1,40}) 없음$', (t, x) => `${t(x)} missing`], ['^(.{0,40}?) ?' + N + '(g|ml|개|[가-힣]{1,3}) 부족$', (t, x, n, u) => `${x ? t(x) + ' ' : ''}${u === '개' ? pcs(n) : n + (u.length > 2 || /[가-힣]/.test(u) ? ' ' + t(u) : u)} short`], ['^(.{1,40}) 보유$', (t, x) => `have ${t(x)}`], ['^보유$', () => 'in fridge'], ['^부족$', () => 'short'],
    ['^타이머 (.+) 맞췄어요\\.$', (t, x) => `Timer set for ${dur(x)}.`], ['^타이머 (.+) 남았어요\\.$', (t, x) => `${dur(x)} left on the timer.`],
    ['^그 단계는 없어요\\. 전체 (\\d+)단계예요\\.$', (t, n) => `There is no such step. This recipe has ${n} steps.`],
    ['^(.{1,40}?)[은는] (.{1,30}) 넣어요\\.$', (t, x, a) => `Use ${amt(t(a))} of ${t(x)}.`], ['^(.{1,40}?)[은는] 양이 적혀 있지 않아요\\.$', (t, x) => `The recipe gives no amount for ${t(x)}.`],
    ['^(.{1,40}?)[은는] 빼기로 했어요\\.$', (t, x) => `You chose to skip ${t(x)}.`],
    ['^전체 (\\d+)단계 중 (\\d+)단계예요\\.$', (t, a, b) => `You are on step ${b} of ${a}.`], ['^이 레시피를 (\\d+)번 요리했어요\\.$', (t, n) => `You have cooked this recipe ${times(n)}.`], ['^남는 양 ' + N + '(.+)$', (t, n, u) => `${u === '개' ? pcs(n) : n + t(u)} left`], ['^' + N + '(g|kg|ml|L|l|개|[가-힣]{1,3})만 있어요$', (t, n, u) => `You only have ${u === '개' ? pcs(n) : n + t(u)}`],
    ['^냉장고에서 (.+)만큼 뺐어요\\.$', (t, x) => `Removed from My Fridge: ${x.split(', ').map(t).join(', ')}.`], ['^별 (\\d)개$', (t, n) => `${n} star${n === '1' ? '' : 's'}`], ['^별점 (\\d)점$', (t, n) => `Rated ${n} of 5`],
    ['^(.+) 하나 (줄이기|늘리기)$', (t, x, d) => `One ${d === '줄이기' ? 'less' : 'more'} ${t(x)}`], ['^(.+) 사용량$', (t, x) => `${t(x)} amount used`], ['^(.+) 단위$', (t, x) => `${t(x)} unit`], ['^(.+) 수량 바꾸기$', (t, x) => `Change amount of ${t(x)}`], ['^(.+) 직접 추가$', (t, x) => `Add your own: ${t(x)}`], ['^(.{1,40}) 추가$', (t, x) => `Add ${t(x)}`], ['^(.+) 지우기$', (t, x) => `Remove ${t(x)}`], ['^(.+) 점수$', (t, x) => `${t(x)} rating`],
    ['^(.{1,100}?)[을를] 뺐어요$', (t, x) => `${t(x)} removed from My Fridge`], ['^(.{1,100}?)[을를] 냉장고에 넣었어요$', (t, x) => `${t(x)} added to My Fridge`], ['^(.{1,100}) 수량을 바꿨어요$', (t, x) => `${t(x)} amount updated`],
    ['^(.+)의 부엌$', (t, x) => `${x}'s kitchen`], ['^저장 (\\d+)$', (t, n) => `${n} saved`], ['^찜한 요리 (\\d+)$', (t, n) => `${n} saved dishes`], ['^(.+) 님, 반가워요!$', (t, x) => `Welcome, ${x}!`], ['^최근 검색 (\\d+)개$', (t, n) => `${n} recent searches`], ['^요리한 레시피 (\\d+)개$', (t, n) => `${n} recipes cooked`],
    ['^(.+)의 사용량은 0보다 큰 숫자로 입력해 주세요\\.$', (t, x) => `Enter an amount above 0 for ${t(x)}.`], ['^(.+)의 단위를 확인해 주세요\\.$', (t, x) => `Please check the unit for ${t(x)}.`], ['^(.+)은\\(는\\) ' + N + '(\\S+)만 있어요\\. 사용량을 확인해 주세요\\.$', (t, x, n, u) => `You only have ${u === '개' ? pcs(n) : n + t(u)} of ${t(x)}. Please check the amount used.`], ['^Supabase 요청이 실패했습니다 (\\(.+\\))\\.$', (t, x) => `The database request failed ${x}.`], ['^Supabase 조회가 실패했습니다 (\\(.+\\).*)$', (t, x) => `Could not read the database ${x}`], ['^외부 API 요청이 실패했습니다 (\\(.+\\))\\.$', (t, x) => `The AI service request failed ${x}.`],
    ['^ANSWER_API.*설정해 주세요\\.$', () => 'The AI service is not set up.'], ['^SUPABASE_URL.*설정해 주세요\\.$', () => 'The database is not set up.'],
    [`^(.+) (${N}(?:g|kg|ml|L|l|개))$`, (t, n, a) => `${t(n)} ${amt(a)}`],
  ].map(([re, f]) => [new RegExp(re), f]);
  const HANGUL = /[가-힣]/, ATTRS = ['placeholder', 'aria-label', 'title', 'alt'];
  const server = new Map(), skip = new Set(), tries = new Map(), queue = new Set(), reverse = new Map(), flight = new Map();
  const nodes = new WeakMap(), attrs = new WeakMap();  // 화면에 쓴 영어 → 원래 한국어
  let lang = 'ko', timer = 0;
  try { if (localStorage.getItem('mateat.lang') === 'en') lang = 'en'; } catch { /* 저장소를 쓸 수 없으면 한국어 */ }

  function find(s, ctx, want) {
    if (!HANGUL.test(s)) return s;
    const ui = (ctx && UI[`${ctx}|${s}`]) || UI[s] || server.get(s); if (ui) return ui;
    for (const [re, f] of RULES) { const m = re.exec(s); if (m) return f(x => find(x, ctx, want), ...m.slice(1)); }
    if (!skip.has(s)) { if (want) want(s); return s; }  // 서버에 먼저 물어봅니다.
    // 레시피 DB의 문장이 아니면 구분 기호로 나눠 조각마다 바꿉니다.
    const parts = s.split(/(\s*[,·()→\n“”"]+\s*)/);
    return parts.length < 2 ? s : parts.map((p, i) => i % 2 ? p : p ? find(p, ctx, want) : p).join('');
  }
  const ask = s => { if (!server.has(s) && !skip.has(s) && (tries.get(s) || 0) < 3) queue.add(s); if (!timer) timer = setTimeout(flush, 30); };
  function tr(s, ctx, request = ask) { const core = s.trim(); if (!core) return s; const out = find(core, ctx, request);
    if (out !== core && !HANGUL.test(out)) reverse.set(out.toLowerCase(), core);
    return s.replace(core, () => out); }
  function load(texts, scope, recipeId) {
    const todo = texts.filter(x => !server.has(x) && !skip.has(x) && !flight.has(x)), jobs = new Set(texts.map(x => flight.get(x)).filter(Boolean));
    for (let i = 0; i < todo.length;) { const part = []; let size = 0;
      while (i < todo.length && part.length < 40 && size < 6000) { size += todo[i].length; part.push(todo[i++]); }
      const job = fetch('/api/translate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ texts: part, scope, recipe_id: recipeId }) })
        .then(r => r.ok ? r.json() : Promise.reject()).then(d => { for (const [k, v] of Object.entries(d.translations)) server.set(k, v); if (!scope) d.unknown.forEach(x => skip.add(x)); }).catch(() => {})
        .then(() => { for (const x of part) { flight.delete(x); if (!server.has(x) && !skip.has(x)) tries.set(x, (tries.get(x) || 0) + 1); } if (lang === 'en') walk(document.body); });
      part.forEach(x => flight.set(x, job)); jobs.add(job); }
    return Promise.all(jobs);
  }
  async function recipeContent(id, values, title) {
    const texts = [...new Set(values.filter(x => typeof x === 'string').map(x => x.trim()))].filter(x => HANGUL.test(x));
    const key = 'mateat.recipe-en.v1';
    let stored = [];
    try { const rows = JSON.parse(localStorage.getItem(key) || '[]'); if (Array.isArray(rows)) stored = rows; } catch {}
    const entry = stored.find(row => row?.id === id);
    for (const text of texts) {
      const english = entry?.translations?.[text];
      if (typeof english === 'string' && !HANGUL.test(english)) server.set(text, english);
      if (!server.has(text) && !UI[text]) skip.delete(text);
    }
    if (title) server.set(title[0].trim(), title[1]);
    await load(texts.filter(text => !UI[text]), 'recipe_content', id);
    const complete = texts.every(text => UI[text] || server.has(text));
    if (complete) {
      const translations = Object.fromEntries(texts.filter(text => server.has(text)).map(text => [text, server.get(text)]));
      try { localStorage.setItem(key, JSON.stringify([{id, translations}, ...stored.filter(row => row?.id !== id)].slice(0, 12))); } catch {}
    }
    return complete;
  }
  function flush() {
    timer = 0;
    const list = [...queue];
    queue.clear();
    if (lang === 'en' && list.length) load(list);
    document.documentElement.classList.toggle('translating', flight.size > 0);
    Promise.all(flight.values()).then(() => document.documentElement.classList.toggle('translating', flight.size > 0));
  }

  const ctxOf = el => { const e = el.closest('[data-act],[data-go],.item,.nonev,#vst'); return e ? e.dataset.act || e.dataset.go || (e.id || e.classList[0]) : ''; };
  function text(n) { const saved = nodes.get(n), ko = saved && saved.en === n.data ? saved.ko : n.data, el = n.parentElement;
    if (!el || !HANGUL.test(ko) || el.closest('[translate="no"],script,style,textarea')) return;
    if (el.tagName === 'OPTION' && !el.hasAttribute('value')) el.setAttribute('value', ko);  // 값은 한국어 그대로
    const out = lang === 'en' ? tr(ko, ctxOf(el)) : ko; nodes.set(n, { ko, en: out }); if (out !== n.data) n.data = out; }
  function attr(el) { for (const a of ATTRS) { const v = el.getAttribute(a); if (!v) continue; const all = attrs.get(el) || {}, ko = all[a] && all[a].en === v ? all[a].ko : v;
    if (!HANGUL.test(ko)) continue; const out = lang === 'en' ? tr(ko, ctxOf(el)) : ko; attrs.set(el, { ...all, [a]: { ko, en: out } }); if (out !== v) el.setAttribute(a, out); } }
  function walk(root) { if (root.nodeType === 3) return text(root); if (root.nodeType !== 1) return;
    attr(root); for (const el of root.querySelectorAll(ATTRS.map(a => `[${a}]`).join())) attr(el);
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const list = []; while (w.nextNode()) list.push(w.currentNode); list.forEach(text); }
  function apply() { document.documentElement.lang = lang; document.title = lang === 'en' ? UI['MATEat · 나의 주방'] : 'MATEat · 나의 주방'; walk(document.body); }
  new MutationObserver(list => { if (lang !== 'en') return; for (const m of list) m.type === 'childList' ? m.addedNodes.forEach(walk) : m.type === 'attributes' ? attr(m.target) : text(m.target); })
    .observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  apply();
  return {
    get lang() { return lang; },
    set(v) { if (v === lang) return; lang = v; try { localStorage.setItem('mateat.lang', v); } catch { /* 저장하지 못해도 이 화면에는 적용 */ } apply(); },
    t: s => lang === 'en' ? tr(s) : s,                                        // 지금 언어로
    cachedEnglish(s) { const text = s.trim(); return HANGUL.test(text) ? UI[text] || server.get(text) : s; },
    back: s => lang === 'en' && reverse.get(s.toLowerCase()) || s,            // 화면에 나온 영어 → 원래 한국어
    ready: s => lang !== 'en' || find(s) !== s || !HANGUL.test(s), load, recipeContent,
  };
})();
