from flask import Flask, render_template, request, jsonify, session
import random
import json
from datetime import datetime
from itertools import permutations

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-in-production'

# 1대1 대전 게임 클래스
class DuelGame:
    def __init__(self):
        self.user_answer = None  # 사용자가 생각한 숫자
        self.ai_answer = None    # AI가 생각한 숫자
        self.level = 'normal'
        self.digits = 4
        self.allow_duplicates = False
        self.user_attempts = 0
        self.ai_attempts = 0
        self.user_history = []
        self.ai_history = []
        self.user_won = False
        self.ai_won = False
        self.game_over = False
        self.game_mode = 'waiting'  # waiting, playing, finished
        self.current_turn = 'user'  # user 또는 ai
        self.ai_possibilities = []  # AI 추론용 가능한 숫자 목록
        
    def reset(self, level='normal'):
        """새 게임 시작"""
        self.level = level
        self.game_mode = 'playing'  # 바로 게임 시작
        self.current_turn = 'ai'  # AI가 먼저 추측 (사용자 숫자 맞추기)
        
        if level == 'easy':
            self.digits = 3
            self.allow_duplicates = True
        elif level == 'hard':
            self.digits = 5
            self.allow_duplicates = False
        else:  # normal
            self.digits = 4
            self.allow_duplicates = False
        
        self.user_answer = None
        self.ai_answer = None
        self.user_attempts = 0
        self.ai_attempts = 0
        self.user_history = []
        self.ai_history = []
        self.user_won = False
        self.ai_won = False
        self.game_over = False
        self.ai_possibilities = []
        self.personality = 'normal'  # AI 성격
        self.items = {'hint': 0}  # 아이템
        self.achievements = {
            'genius': False,  # 4턴 안에 맞추기
            'win_streak': 0,  # 연승
            'no_hint': True   # 힌트 안 쓰고 클리어
        }
        self.used_hint = False
        
        # AI 답 생성
        self.generate_ai_answer()
        
        # AI 추론 초기화
        self.initialize_ai_reasoning()
    
    def generate_ai_answer(self):
        """AI의 답 생성"""
        if self.allow_duplicates:
            self.ai_answer = ''.join([str(random.randint(0, 9)) for _ in range(self.digits)])
        else:
            digits = list(range(10))
            random.shuffle(digits)
            self.ai_answer = ''.join(map(str, digits[:self.digits]))
    
    def initialize_ai_reasoning(self):
        """AI 추론 시스템 초기화"""
        # 가능한 모든 숫자 조합 생성
        if self.allow_duplicates:
            # 중복 허용: 단순히 랜덤 추측
            self.ai_possibilities = []
        else:
            # 중복 없음: 가능한 모든 조합 생성
            digits = [str(i) for i in range(10)]
            self.ai_possibilities = list(permutations(digits, self.digits))
            random.shuffle(self.ai_possibilities)
    
    def set_user_answer(self, answer):
        """사용자가 생각한 숫자 설정 (AI에게는 알려주지 않음)"""
        if len(answer) != self.digits or not answer.isdigit():
            return False
        if not self.allow_duplicates and len(set(answer)) != self.digits:
            return False
        self.user_answer = answer  # 세션에만 저장, AI는 모름
        self.game_mode = 'playing'
        return True
    
    def calculate_strikes_balls(self, guess, answer):
        """스트라이크/볼 계산"""
        strikes = 0
        balls = 0
        
        # 스트라이크 계산
        for i in range(self.digits):
            if guess[i] == answer[i]:
                strikes += 1
        
        # 볼 계산
        answer_remaining = []
        guess_remaining = []
        
        for i in range(self.digits):
            if guess[i] != answer[i]:
                answer_remaining.append(answer[i])
                guess_remaining.append(guess[i])
        
        answer_counts = {}
        guess_counts = {}
        
        for digit in answer_remaining:
            answer_counts[digit] = answer_counts.get(digit, 0) + 1
        
        for digit in guess_remaining:
            guess_counts[digit] = guess_counts.get(digit, 0) + 1
        
        for digit in guess_counts:
            if digit in answer_counts:
                balls += min(guess_counts[digit], answer_counts[digit])
        
        return strikes, balls
    
    def user_guess(self, guess):
        """사용자가 AI의 숫자 추측"""
        if self.game_over or self.current_turn != 'user':
            return None
        
        if len(guess) != self.digits or not guess.isdigit():
            return None
        
        if not self.allow_duplicates and len(set(guess)) != self.digits:
            return None
        
        self.user_attempts += 1
        strikes, balls = self.calculate_strikes_balls(guess, self.ai_answer)
        
        result = {
            'guess': guess,
            'strikes': strikes,
            'balls': balls,
            'attempt': self.user_attempts
        }
        
        self.user_history.append(result)
        
        if strikes == self.digits:
            self.user_won = True
            self.game_over = True
            result['message'] = f'🎉 축하합니다! AI의 숫자 {self.ai_answer}를 맞추셨습니다!'
            
            # 업적 체크
            if self.user_attempts <= 4:
                self.achievements['genius'] = True
            
            # 연승 체크
            win_streak = session.get('win_streak', 0) + 1
            session['win_streak'] = win_streak
            self.achievements['win_streak'] = win_streak
            
            # 노힌트 체크
            if not self.used_hint:
                self.achievements['no_hint'] = True
        else:
            result['message'] = f'{strikes}스트라이크 {balls}볼'
            self.current_turn = 'ai'  # 다음은 AI 턴
        
        return result
    
    def skip_ai_turn(self):
        """AI 턴 스킵"""
        if self.items.get('skip_turn', 0) > 0:
            self.items['skip_turn'] -= 1
            self.current_turn = 'user'
            return True
        return False
    
    def get_hint(self):
        """AI 숫자 힌트"""
        if self.items.get('hint', 0) > 0:
            self.items['hint'] -= 1
            self.used_hint = True
            self.achievements['no_hint'] = False
            
            # 한 자리 숫자 힌트 제공
            hint_index = random.randint(0, self.digits - 1)
            hint_digit = self.ai_answer[hint_index]
            hint_position = hint_index + 1
            
            return {
                'success': True,
                'hint': f'{hint_position}번째 자리는 {hint_digit}입니다!',
                'items': self.items  # 아이템 상태도 함께 반환
            }
        return {'success': False, 'message': '힌트 아이템이 없습니다.'}
    
    def ai_guess(self):
        """AI가 사용자의 숫자 추측 (사용자가 직접 스트라이크/볼 입력)"""
        if self.game_over or self.current_turn != 'ai':
            return None
        
        self.ai_attempts += 1
        
        # AI 추론 로직
        if self.allow_duplicates:
            # 중복 허용: 랜덤 추측
            guess = ''.join([str(random.randint(0, 9)) for _ in range(self.digits)])
        else:
            # 중복 없음: 가능한 숫자 중에서 선택
            if self.ai_possibilities:
                guess = ''.join(self.ai_possibilities[0])
            else:
                # 모든 가능성 소진 시 랜덤
                digits = list(range(10))
                random.shuffle(digits)
                guess = ''.join(map(str, digits[:self.digits]))
        
        # 사용자가 직접 스트라이크/볼을 입력하므로 여기서는 추측만 반환
        result = {
            'guess': guess,
            'strikes': None,  # 사용자가 입력할 예정
            'balls': None,    # 사용자가 입력할 예정
            'attempt': self.ai_attempts,
            'waiting_for_result': True  # 사용자 입력 대기 중
        }
        
        # 임시로 히스토리에 추가 (결과 입력 후 업데이트됨)
        self.ai_history.append(result)
        self.current_turn = 'waiting_result'  # 사용자 결과 입력 대기
        
        return result
    
    def set_ai_guess_result(self, guess, strikes, balls):
        """사용자가 입력한 AI 추측 결과 설정"""
        # 마지막 AI 추측 찾기
        if not self.ai_history:
            return False
        
        last_result = self.ai_history[-1]
        if last_result['guess'] != guess or not last_result.get('waiting_for_result'):
            return False
        
        # 결과 업데이트
        last_result['strikes'] = strikes
        last_result['balls'] = balls
        last_result['waiting_for_result'] = False
        
        # AI 추론 시스템 업데이트 (불가능한 조합 제거)
        if not self.allow_duplicates and self.ai_possibilities:
            # 이전 히스토리와 현재 결과를 모두 고려
            history_for_check = self.ai_history[:-1] + [last_result]
            self.ai_possibilities = [p for p in self.ai_possibilities 
                                   if self.is_possible_answer(''.join(p), last_result, history_for_check)]
        
        if strikes == self.digits:
            self.ai_won = True
            self.game_over = True
            last_result['message'] = f'😢 AI가 당신의 숫자를 맞췄습니다!'
            self.current_turn = 'finished'
        else:
            last_result['message'] = f'🤖 AI 추측: {guess} → {strikes}스트라이크 {balls}볼'
            # 사용자 차례로 넘어가지만, 사용자가 AI 숫자를 맞추면 다시 AI가 추측해야 함
            self.current_turn = 'user'  # 다음은 사용자 차례 (AI의 숫자 맞추기)
        
        return True
    
    def get_ai_turn_message(self, strikes, balls, user_history):
        """AI 턴 메시지 생성 (성격별)"""
        if not hasattr(self, 'personality') or self.personality == 'normal':
            return None
        
        # 성격별 메시지는 챗봇에서 처리
        return None
    
    def is_possible_answer(self, candidate, last_result, history):
        """후보가 가능한 답인지 확인 (AI 추론용)"""
        # 모든 이전 결과와 일치하는지 확인
        for h in history:
            if h.get('waiting_for_result'):
                continue  # 아직 결과가 입력되지 않은 추측은 건너뛰기
            strikes, balls = self.calculate_strikes_balls(h['guess'], candidate)
            if strikes != h['strikes'] or balls != h['balls']:
                return False
        return True
    

# 챗봇 응답 생성
class Chatbot:
    def __init__(self, personality='normal'):
        self.personality = personality
        self.personalities = {
            'genius': {
                'name': '수학 천재 AI',
                'greeting': [
                    "흠... 숫자의 패턴을 분석해보니 흥미롭군요.",
                    "확률적으로 계산해보면 최적의 추측은...",
                    "논리적으로 접근하면 이 문제는 풀 수 있습니다."
                ],
                'ai_turn': [
                    "내가 계산한 확률을 바탕으로 추측하겠습니다.",
                    "패턴 분석 결과, 이 숫자가 가장 유력합니다.",
                    "조건부 확률을 고려한 최적의 선택입니다."
                ],
                'user_wrong': [
                    "흠... 예상과 다른 결과네요. 재계산이 필요합니다.",
                    "확률적으로 낮은 조합이었습니다. 다시 분석하겠습니다.",
                    "논리적 오류가 있었나봅니다. 다른 접근을 시도하겠습니다."
                ],
                'user_close': [
                    "거의 근접했습니다. 확률이 높아지고 있어요.",
                    "좋은 추측입니다. 논리적으로 올바른 방향입니다."
                ]
            },
            'detective': {
                'name': '추리 소설 탐정',
                'greeting': [
                    "흠... 자네가 방금 낸 숫자를 보니, 완전히 감으로 찍었군?",
                    "이제 패턴을 읽을 차례야, 자네.",
                    "증거를 모아보니 자네의 숫자 패턴이 보이는군."
                ],
                'ai_turn': [
                    "자네의 추측을 분석해보니... 흥미롭군.",
                    "이제 내가 증거를 바탕으로 추측해보겠네.",
                    "자네의 실수를 통해 힌트를 얻었어."
                ],
                'user_wrong': [
                    "흠... 자네가 방금 낸 숫자를 보니, 완전히 감으로 찍었군?",
                    "이런 실수를 하다니... 자네의 패턴이 보이기 시작하네.",
                    "증거가 쌓이고 있어. 조만간 정체를 파악하겠어."
                ],
                'user_close': [
                    "좋아, 자네도 점점 패턴을 읽고 있군.",
                    "거의 다 왔네. 한 번만 더 생각해보게."
                ]
            },
            'friend': {
                'name': '친한 친구',
                'greeting': [
                    "야야! 게임 시작한다!",
                    "와 진짜 재밌겠다 ㅋㅋ",
                    "이거 나랑 하기 약간 설레는데? ㅋㅋ"
                ],
                'ai_turn': [
                    "자 내 차례다!",
                    "이제 내가 찍어볼게 ㅋㅋ",
                    "내 추측은 이거야!"
                ],
                'user_wrong': [
                    "와 그걸 이렇게 틀려? ㅋㅋ",
                    "이제 조금만 더 생각해봐도 되는데 그걸 또 이렇게 내네... 귀엽긴 한데?",
                    "아이고 ㅋㅋ 그래도 괜찮아!"
                ],
                'user_close': [
                    "오 거의 다 왔는데? 화이팅!",
                    "조금만 더! 진짜 조금만!"
                ]
            },
            'park': {
                'name': '박명수',
                'greeting': [
                    "어우 하기 싫어...",
                    "왜 불러...",
                    "어... 이거 또 해야 해?"
                ],
                'ai_turn': [
                    "어... 이제 내 차례냐?",
                    "하... 어쩔 수 없지, 해보자.",
                    "이게 스트라이큰가..? 스트라이크네;;"
                ],
                'user_wrong': [
                    "어우... 틀렸네.",
                    "이거 아닌데? 뭔가 이상한데?",
                    "하... 또 틀렸네..."
                ],
                'user_close': [
                    "어... 거의 다 왔네?",
                    "이제 조금만 더 하면 되는데?"
                ]
            }
        }
        self.responses = {
            'greeting': [
                "안녕하세요! 1대1 숫자야구 대전에 오신 것을 환영합니다!",
                "반갑습니다! 서로의 숫자를 맞춰보세요!",
                "안녕! 먼저 당신의 숫자를 설정하고 게임을 시작해봐요!"
            ],
            'hint': {
                'easy': [
                    "힌트: 3자리 숫자예요! (중복 허용)",
                    "힌트: 0부터 9까지의 숫자를 사용해요!",
                    "힌트: 같은 숫자를 여러 번 사용해도 돼요!",
                    "힌트: 자리와 숫자가 모두 맞으면 스트라이크, 숫자만 맞으면 볼이에요!",
                    "힌트: 쉬운 모드니까 천천히 생각해봐요!",
                    "힌트: 스트라이크가 많다면 그 자리 주변을 집중해서 보세요!"
                ],
                'normal': [
                    "힌트: 4자리 숫자 모두 다른 숫자예요!",
                    "힌트: 0부터 9까지의 숫자를 사용해요!",
                    "힌트: 자리와 숫자가 모두 맞으면 스트라이크, 숫자만 맞으면 볼이에요!",
                    "힌트: 스트라이크가 많다면 그 자리 주변을 집중해서 보세요!",
                    "힌트: 볼이 많다면 숫자들은 맞지만 위치를 바꿔야 해요!"
                ],
                'hard': [
                    "힌트: 5자리 숫자 모두 다른 숫자예요!",
                    "힌트: 0부터 9까지의 숫자를 사용해요!",
                    "힌트: 10번 안에 맞춰야 해요!",
                    "힌트: 자리와 숫자가 모두 맞으면 스트라이크, 숫자만 맞으면 볼이에요!",
                    "힌트: 시도 횟수를 신중하게 사용하세요!",
                    "힌트: 스트라이크가 많다면 그 자리 주변을 집중해서 보세요!"
                ]
            },
            'encouragement': [
                "좋아요! 계속 도전해보세요!",
                "화이팅! 금방 맞출 수 있을 거예요!",
                "조금만 더 힘내세요!",
                "실수는 누구나 하는 거예요. 다시 시도해봐요!"
            ],
            'congratulations': [
                "와! 정말 잘했어요!",
                "대단해요! 축하합니다!",
                "역시 실력자시네요!",
                "멋져요! 정답입니다!"
            ]
        }
    
    def get_response(self, user_message, game_state=None):
        """사용자 메시지에 따른 챗봇 응답 생성"""
        user_message = user_message.lower().strip()
        
        # 인사말
        if any(word in user_message for word in ['안녕', '하이', 'hi', 'hello', '안녕하세요']):
            return random.choice(self.responses['greeting'])
        
        # 힌트 요청
        if any(word in user_message for word in ['힌트', 'hint', '도움', '도와줘', '어떻게']):
            level = game_state.get('level', 'normal') if game_state else 'normal'
            hints = self.responses['hint'].get(level, self.responses['hint']['normal'])
            # Easy 모드는 힌트를 더 자주 줌
            if level == 'easy' and game_state and game_state.get('attempts', 0) > 0:
                # Easy 모드에서는 힌트를 더 친절하게
                return random.choice(hints) + " 😊"
            return random.choice(hints)
        
        # 격려
        if any(word in user_message for word in ['어렵', '힘들', '막막', '모르겠']):
            return random.choice(self.responses['encouragement'])
        
        # 축하 관련
        if any(word in user_message for word in ['맞췄', '성공', '정답']):
            return random.choice(self.responses['congratulations'])
        
        # 게임 상태에 따른 응답
        if game_state and 'history' in game_state and len(game_state['history']) > 0:
            last_result = game_state['history'][-1]
            strikes = last_result.get('strikes', 0)
            balls = last_result.get('balls', 0)
            attempts = last_result.get('attempt', 0)
            level = game_state.get('level', 'normal')
            digits = game_state.get('digits', 4)
            
            # Easy 모드는 힌트를 더 자주 제공
            if level == 'easy':
                if attempts % 2 == 0:  # 2번마다 힌트 제공
                    hints = self.responses['hint'].get('easy', [])
                    return random.choice(hints) + " 😊"
            
            if strikes == 0 and balls == 0:
                if level == 'easy':
                    return f"아웃이에요! {digits}자리 숫자, 중복도 괜찮아요. 다시 시도해보세요! 😊"
                return f"아웃이에요! 다른 숫자를 시도해보세요. (시도 횟수: {attempts}회)"
            
            # Hard 모드 시도 횟수 경고
            if level == 'hard':
                max_attempts = 10
                remaining = max_attempts - attempts
                if remaining <= 3:
                    return f"⚠️ 남은 기회가 {remaining}회뿐이에요! 신중하게 생각해보세요!"
            
            if strikes >= digits - 1:
                return f"와! 거의 다 맞췄어요! {strikes}스트라이크로 정답에 아주 가까워요!"
            elif strikes >= digits - 2:
                return f"좋아요! {strikes}스트라이크면 꽤 가까워요!"
            elif balls >= digits - 1:
                return f"{balls}볼이에요! 숫자들은 맞는데 위치만 바꿔보세요!"
            elif strikes + balls >= digits - 1:
                return f"좋은 추측이에요! 계속 시도해보세요!"
        
        # 기본 응답
        level = game_state.get('level', 'normal') if game_state else 'normal'
        digits = {'easy': 3, 'normal': 4, 'hard': 5}.get(level, 4)
        default_responses = [
            "흠... 다시 생각해볼게요!",
            f"{digits}자리 숫자를 입력해보세요!",
            "게임을 즐기고 계신가요?",
            "힌트가 필요하면 '힌트'라고 입력해보세요!"
        ]
        return random.choice(default_responses)

# 전역 게임 인스턴스
duel_game = DuelGame()
chatbot = Chatbot('normal')

@app.route('/')
def index():
    """메인 페이지"""
    if 'game_id' not in session:
        session['game_id'] = datetime.now().strftime('%Y%m%d%H%M%S')
        session['chat_history'] = []
    
    return render_template('index.html')

@app.route('/api/new-game', methods=['POST'])
def new_game():
    """새 게임 시작"""
    global duel_game, chatbot
    data = request.json
    level = data.get('level', 'normal')
    personality = data.get('personality', 'normal')
    
    duel_game.reset(level)
    duel_game.personality = personality
    chatbot = Chatbot(personality)
    
    # 아이템 지급 (normal, hard만)
    if level in ['normal', 'hard']:
        duel_game.items = {'hint': 1}
    else:
        duel_game.items = {'hint': 0}
    
    # 업적 초기화
    duel_game.achievements = {
        'genius': False,
        'win_streak': session.get('win_streak', 0),
        'no_hint': True
    }
    duel_game.used_hint = False
    
    session['chat_history'] = []
    session['game_level'] = level
    session['personality'] = personality
    session['user_answer'] = None  # 사용자는 숫자를 입력하지 않음
    
    # 게임 시작 시 AI가 첫 추측
    ai_first_guess = None
    if duel_game.current_turn == 'ai':
        ai_first_guess = duel_game.ai_guess()
    
    level_names = {
        'easy': '쉬움',
        'normal': '보통',
        'hard': '어려움'
    }
    
    personality_names = {
        'normal': '일반',
        'genius': '수학 천재 AI',
        'detective': '추리 소설 탐정',
        'friend': '친한 친구',
        'park': '박명수'
    }
    
    response_data = {
        'success': True,
        'message': f'{level_names.get(level, "보통")} 난이도, {personality_names.get(personality, "일반")} 성격으로 게임이 시작되었습니다!',
        'level': level,
        'personality': personality,
        'digits': duel_game.digits,
        'items': duel_game.items,
        'mode': 'duel'
    }
    
    if ai_first_guess:
        response_data['ai_first_guess'] = ai_first_guess
    
    return jsonify(response_data)

@app.route('/api/set-user-answer', methods=['POST'])
def set_user_answer():
    """사용자가 생각한 숫자 설정"""
    global duel_game
    data = request.json
    answer = data.get('answer', '')
    
    if not answer:
        return jsonify({
            'success': False,
            'message': '숫자를 입력해주세요.'
        }), 400
    
    if duel_game.set_user_answer(answer):
        session['user_answer'] = answer
        return jsonify({
            'success': True,
            'message': f'좋아요! 당신의 숫자를 {answer}로 설정했습니다. 이제 서로의 숫자를 맞춰봐요!'
        })
    else:
        expected_length = duel_game.digits
        if not duel_game.allow_duplicates:
            return jsonify({
                'success': False,
                'message': f'중복되지 않은 {expected_length}자리 숫자를 입력해주세요.'
            }), 400
        else:
            return jsonify({
                'success': False,
                'message': f'{expected_length}자리 숫자를 입력해주세요.'
            }), 400

@app.route('/api/user-guess', methods=['POST'])
def user_guess():
    """사용자가 AI의 숫자 추측"""
    global duel_game
    data = request.json
    guess = data.get('guess', '')
    
    if duel_game.game_mode != 'playing':
        return jsonify({
            'success': False,
            'message': '먼저 당신의 숫자를 설정해주세요.'
        }), 400
    
    if duel_game.current_turn != 'user':
        return jsonify({
            'success': False,
            'message': '지금은 AI의 차례입니다.'
        }), 400
    
    result = duel_game.user_guess(guess)
    
    if result is None:
        expected_length = duel_game.digits
        if not duel_game.allow_duplicates:
            return jsonify({
                'success': False,
                'message': f'중복되지 않은 {expected_length}자리 숫자를 입력해주세요.'
            }), 400
        else:
            return jsonify({
                'success': False,
                'message': f'{expected_length}자리 숫자를 입력해주세요.'
            }), 400
    
    response = {
        'success': True,
        'result': result,
        'game_over': duel_game.game_over,
        'user_won': duel_game.user_won,
        'turn': duel_game.current_turn
    }
    
    # 사용자가 맞췄거나 아직 게임이 진행 중이면 AI가 추측
    if not duel_game.game_over and duel_game.current_turn == 'ai':
        ai_result = duel_game.ai_guess()
        if ai_result:
            response['ai_result'] = ai_result
            response['waiting_for_result'] = ai_result.get('waiting_for_result', False)
            response['turn'] = duel_game.current_turn
    
    return jsonify(response)

@app.route('/api/ai-guess-result', methods=['POST'])
def ai_guess_result():
    """사용자가 입력한 AI 추측 결과"""
    global duel_game, chatbot
    data = request.json
    guess = data.get('guess', '')
    strikes = data.get('strikes', -1)
    balls = data.get('balls', -1)
    
    if strikes < 0 or balls < 0 or strikes + balls > duel_game.digits:
        return jsonify({
            'success': False,
            'message': '올바른 스트라이크/볼 값을 입력해주세요.'
        }), 400
    
    if duel_game.set_ai_guess_result(guess, strikes, balls):
        response = {
            'success': True,
            'game_over': duel_game.game_over,
            'ai_won': duel_game.ai_won,
            'turn': duel_game.current_turn,
            'message': f'✅ 결과 입력: {guess} → {strikes}스트라이크 {balls}볼'
        }
        
        if duel_game.game_over:
            if duel_game.ai_won:
                response['message'] = f'😢 AI가 당신의 숫자를 맞췄습니다! (정답: {guess})'
                session['win_streak'] = 0  # 연승 리셋
        else:
            # 다음은 사용자 차례 (AI의 숫자 맞추기)
            response['message'] += '\n이제 당신 차례예요! AI의 숫자를 맞춰보세요!'
        
        return jsonify(response)
    else:
        return jsonify({
            'success': False,
            'message': '잘못된 요청입니다.'
        }), 400

@app.route('/api/ai-next-guess', methods=['POST'])
def ai_next_guess():
    """다음 AI 추측 가져오기 (사용자 숫자 맞추기)"""
    global duel_game, chatbot
    
    if duel_game.game_over:
        return jsonify({
            'success': False,
            'message': '게임이 이미 종료되었습니다.'
        }), 400
    
    if duel_game.current_turn != 'ai':
        return jsonify({
            'success': False,
            'message': f'지금은 AI 차례가 아닙니다. (현재 턴: {duel_game.current_turn})'
        }), 400
    
    # AI 추측
    ai_result = duel_game.ai_guess()
    
    if ai_result:
        personality_message = None
        # AI 성격별 메시지
        if hasattr(chatbot, 'personalities') and duel_game.personality in chatbot.personalities:
            personality_data = chatbot.personalities[duel_game.personality]
            if 'ai_turn' in personality_data:
                personality_message = f"💭 {random.choice(personality_data['ai_turn'])}"
        
        return jsonify({
            'success': True,
            'ai_guess': ai_result,
            'personality_message': personality_message
        })
    
    return jsonify({
        'success': False,
        'message': 'AI 추측을 생성할 수 없습니다.'
    }), 400

@app.route('/api/chat', methods=['POST'])
def chat():
    """챗봇과 대화 (1대1 대전 통합)"""
    global duel_game
    data = request.json
    user_message = data.get('message', '')
    
    if not user_message:
        return jsonify({
            'success': False,
            'message': '메시지를 입력해주세요.'
        }), 400
    
    user_message_clean = user_message.strip()
    
    # 숫자 추측 처리 (사용자가 AI의 숫자를 맞추는 경우)
    if user_message_clean.isdigit():
        digits = duel_game.digits
        if len(user_message_clean) == digits:
            # 사용자가 AI 숫자 추측
            if duel_game.game_mode == 'playing' and duel_game.current_turn == 'user':
                result = duel_game.user_guess(user_message_clean)
                if result:
                    response_msgs = []
                    
                    # 사용자 추측 결과
                    user_result_msg = f"당신의 추측: {result['guess']} → {result['message']}"
                    response_msgs.append(user_result_msg)
                    
                    # 게임 종료 체크
                    if duel_game.game_over:
                        if duel_game.user_won:
                            response_msgs.append("🎉🎉🎉 당신이 승리했습니다! 🎉🎉🎉")
                            # 업적 표시
                            achievements_msg = []
                            if duel_game.achievements.get('genius'):
                                achievements_msg.append("🏆 두뇌 풀가동 업적 달성!")
                            if duel_game.achievements.get('win_streak', 0) >= 3:
                                achievements_msg.append("🔥 연속 3판 승리 업적 달성!")
                            if duel_game.achievements.get('no_hint'):
                                achievements_msg.append("🎯 노힌트 업적 달성!")
                            if achievements_msg:
                                response_msgs.append("\n".join(achievements_msg))
                    else:
                        # 다음은 AI가 사용자 숫자 추측
                        if duel_game.current_turn == 'ai':
                            response_msgs.append("이제 AI가 당신의 숫자를 추측할 차례예요!")
                    
                    full_response = '\n'.join(response_msgs)
                    
                    # 채팅 기록 저장
                    if 'chat_history' not in session:
                        session['chat_history'] = []
                    
                    session['chat_history'].append({
                        'user': user_message,
                        'bot': full_response,
                        'timestamp': datetime.now().strftime('%H:%M:%S'),
                        'type': 'game'
                    })
                    
                    return jsonify({
                        'success': True,
                        'response': full_response,
                        'type': 'guess',
                        'game_over': duel_game.game_over,
                        'user_won': duel_game.user_won,
                        'turn': duel_game.current_turn,
                        'result': result
                    })
    
    # 일반 대화 처리
    
    # 일반 대화 처리
    game_state = {
        'attempts': duel_game.user_attempts,
        'history': duel_game.user_history,
        'game_over': duel_game.game_over,
        'level': duel_game.level,
        'digits': duel_game.digits,
        'mode': duel_game.game_mode,
        'current_turn': duel_game.current_turn
    }
    
    bot_response = chatbot.get_response(user_message, game_state)
    
    # 채팅 기록 저장
    if 'chat_history' not in session:
        session['chat_history'] = []
    
    session['chat_history'].append({
        'user': user_message,
        'bot': bot_response,
        'timestamp': datetime.now().strftime('%H:%M:%S'),
        'type': 'chat'
    })
    
    return jsonify({
        'success': True,
        'response': bot_response,
        'type': 'chat'
    })

@app.route('/api/game-state', methods=['GET'])
def get_game_state():
    """현재 게임 상태 조회"""
    return jsonify({
        'success': True,
        'mode': duel_game.game_mode,
        'level': duel_game.level,
        'personality': duel_game.personality,
        'digits': duel_game.digits,
        'current_turn': duel_game.current_turn,
        'user_attempts': duel_game.user_attempts,
        'ai_attempts': duel_game.ai_attempts,
        'user_history': duel_game.user_history,
        'ai_history': duel_game.ai_history,
        'game_over': duel_game.game_over,
        'user_won': duel_game.user_won,
        'ai_won': duel_game.ai_won,
        'user_answer_set': session.get('user_answer') is not None,
        'items': duel_game.items,
        'achievements': duel_game.achievements
    })

@app.route('/api/use-item', methods=['POST'])
def use_item():
    """아이템 사용"""
    global duel_game
    data = request.json
    item_type = data.get('item', '')
    
    if item_type == 'hint':
        hint_result = duel_game.get_hint()
        return jsonify(hint_result)
    
    else:
        return jsonify({
            'success': False,
            'message': '잘못된 아이템입니다.'
        }), 400

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
