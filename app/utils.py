from datetime import datetime
from functools import wraps
from flask import abort
from flask_login import current_user


def generate_serial_number(prefix=''):
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    import random
    suffix = ''.join(random.choices('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=6))
    return f"{prefix}{timestamp}{suffix}"


def generate_patient_id():
    return generate_serial_number('P')


def generate_registration_id():
    return generate_serial_number('R')


def generate_consultation_id():
    return generate_serial_number('C')


def generate_prescription_id():
    return generate_serial_number('RX')


def generate_examination_id():
    return generate_serial_number('E')


def generate_hospitalization_id():
    return generate_serial_number('H')


def generate_discharge_id():
    return generate_serial_number('D')


def generate_insurance_budget_id():
    return generate_serial_number('IB')


def generate_insurance_transaction_id():
    return generate_serial_number('IT')


def generate_research_id():
    return generate_serial_number('RS')


def generate_equipment_appointment_id():
    return generate_serial_number('EA')


def generate_notification_id():
    return generate_serial_number('N')


def generate_todo_id():
    return generate_serial_number('T')


def permission_required(permission):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if not current_user.has_role(permission):
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def admin_required(f):
    return permission_required('管理员')(f)


def doctor_required(f):
    return permission_required('医生')(f)


def nurse_required(f):
    return permission_required('护士')(f)


def pharmacist_required(f):
    return permission_required('药师')(f)


def finance_required(f):
    return permission_required('财务')(f)


def admin_education_required(f):
    return permission_required('科教科')(f)


def generate_surgery_id():
    return generate_serial_number('SS')


def generate_task_id():
    return generate_serial_number('STK')


def get_disease_category_by_diagnosis(diagnosis_text):
    if not diagnosis_text:
        return None
    
    from app.models import DiseaseCategory
    
    diagnosis_lower = diagnosis_text.lower()
    
    keywords_map = {
        '肺炎': ['肺炎', '肺部感染', 'pneumonia'],
        '高血压': ['高血压', '血压高', 'hypertension'],
        '糖尿病': ['糖尿病', '血糖高', 'diabetes'],
        '上呼吸道感染': ['上呼吸道感染', '上感', '感冒', '感冒发烧'],
        '急性阑尾炎': ['急性阑尾炎', '阑尾炎', 'appendicitis'],
        '胆囊结石': ['胆囊结石', '胆结石', 'gallstone', 'cholelithiasis'],
    }
    
    for category_name, keywords in keywords_map.items():
        for keyword in keywords:
            if keyword in diagnosis_lower:
                category = DiseaseCategory.query.filter(
                    DiseaseCategory.category_name.contains(category_name)
                ).first()
                if category:
                    return category
    
    return None


def calculate_advanced_plagiarism(text, existing_texts=None):
    if not text or len(text.strip()) < 50:
        return 0.0
    
    import re
    import math
    from collections import Counter
    
    text = re.sub(r'[^\w\s]', '', text.lower())
    text = re.sub(r'\s+', ' ', text).strip()
    
    if len(text.split()) < 10:
        return 0.0
    
    def get_ngrams(text, n):
        words = text.split()
        if len(words) < n:
            return []
        return [' '.join(words[i:i+n]) for i in range(len(words) - n + 1)]
    
    def cosine_similarity(vec1, vec2):
        intersection = set(vec1.keys()) & set(vec2.keys())
        if not intersection:
            return 0.0
        
        numerator = sum([vec1[x] * vec2[x] for x in intersection])
        
        sum1 = sum([vec1[x]**2 for x in vec1.keys()])
        sum2 = sum([vec2[x]**2 for x in vec2.keys()])
        denominator = math.sqrt(sum1) * math.sqrt(sum2)
        
        if not denominator:
            return 0.0
        
        return float(numerator) / denominator
    
    def jaccard_similarity(set1, set2):
        if not set1 or not set2:
            return 0.0
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / union if union > 0 else 0.0
    
    def get_content_words(text):
        stop_words = {
            '的', '是', '在', '了', '和', '与', '或', '及', '这', '那', '有', '无', '为', '以', '于',
            '我', '我们', '你', '您', '他', '她', '它', '他们', '她们', '它们',
            '可以', '能够', '可能', '应该', '必须', '需要', '将', '要', '会', '能',
            '这个', '那个', '这些', '那些', '什么', '怎么', '为什么', '如何',
            '上', '下', '左', '右', '前', '后', '里', '外', '内', '中',
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
            'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
            'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare', 'ought',
            'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'as',
            'into', 'through', 'during', 'before', 'after', 'above', 'below',
            'between', 'under', 'again', 'further', 'then', 'once', 'here',
            'there', 'when', 'where', 'why', 'how', 'all', 'each', 'few',
            'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only',
            'own', 'same', 'so', 'than', 'too', 'very', 's', 't', 'just', 'don', 'now',
            'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you',
            'your', 'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself',
            'she', 'her', 'hers', 'herself', 'it', 'its', 'itself', 'they', 'them',
            'their', 'theirs', 'themselves', 'what', 'which', 'who', 'whom',
            'this', 'that', 'these', 'those', 'am'
        }
        
        words = text.split()
        return [word for word in words if word not in stop_words and len(word) > 2]
    
    content_words = get_content_words(text)
    if len(content_words) < 5:
        return 0.0
    
    word_freq = Counter(content_words)
    total_words = len(content_words)
    
    ngrams_2 = get_ngrams(text, 2)
    ngrams_3 = get_ngrams(text, 3)
    
    total_score = 0.0
    
    if total_words > 0:
        high_freq_threshold = max(3, total_words * 0.05)
        high_freq_words = {word: count for word, count in word_freq.items() if count >= high_freq_threshold}
        high_freq_ratio = sum(high_freq_words.values()) / total_words if total_words > 0 else 0
        total_score += high_freq_ratio * 25
    
    if len(ngrams_2) > 0:
        ngram2_freq = Counter(ngrams_2)
        repeated_ngrams2 = sum(1 for count in ngram2_freq.values() if count > 1)
        total_score += (repeated_ngrams2 / max(len(ngram2_freq), 1)) * 30
    
    if len(ngrams_3) > 0:
        ngram3_freq = Counter(ngrams_3)
        repeated_ngrams3 = sum(1 for count in ngram3_freq.values() if count > 1)
        total_score += (repeated_ngrams3 / max(len(ngram3_freq), 1)) * 30
    
    avg_word_length = sum(len(word) for word in content_words) / len(content_words) if content_words else 0
    if avg_word_length < 3:
        total_score += 5
    elif avg_word_length < 4:
        total_score += 3
    
    sentences = re.split(r'[。！？.!?]', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    if sentences:
        sentence_lengths = [len(s.split()) for s in sentences]
        avg_sentence_length = sum(sentence_lengths) / len(sentence_lengths)
        if avg_sentence_length < 5:
            total_score += 5
    
    if existing_texts:
        for existing_text in existing_texts:
            if not existing_text or len(existing_text.strip()) < 50:
                continue
            
            existing_clean = re.sub(r'[^\w\s]', '', existing_text.lower())
            existing_clean = re.sub(r'\s+', ' ', existing_clean).strip()
            
            existing_words = get_content_words(existing_clean)
            existing_word_freq = Counter(existing_words)
            
            cosine_sim = cosine_similarity(word_freq, existing_word_freq)
            
            word_set1 = set(content_words)
            word_set2 = set(existing_words)
            jaccard_sim = jaccard_similarity(word_set1, word_set2)
            
            existing_ngrams2 = get_ngrams(existing_clean, 2)
            ngram2_sim = 0.0
            if ngrams_2 and existing_ngrams2:
                common_ngrams2 = set(ngrams_2) & set(existing_ngrams2)
                ngram2_sim = len(common_ngrams2) / max(len(set(ngrams_2)), len(set(existing_ngrams2)), 1)
            
            combined_sim = (cosine_sim * 0.4 + jaccard_sim * 0.3 + ngram2_sim * 0.3) * 100
            
            if combined_sim > total_score:
                total_score = combined_sim
    
    return min(max(total_score, 0.0), 100.0)


def check_insurance_budget_for_prescription(patient_id, insurance_amount):
    if insurance_amount <= 0:
        return {'available': True, 'message': '无需医保支付', 'remaining': 0}
    
    from app.models import InsuranceBudget
    
    active_budgets = InsuranceBudget.query.filter_by(
        patient_id=patient_id,
        status='正常'
    ).all()
    
    if not active_budgets:
        return {
            'available': False,
            'message': '该患者无有效医保预算',
            'remaining': 0,
            'frozen': 0,
            'required': insurance_amount
        }
    
    total_available = 0
    total_frozen = 0
    budget_details = []
    
    for budget in active_budgets:
        available = float(budget.remaining_amount) - float(budget.frozen_amount)
        total_available += available
        total_frozen += float(budget.frozen_amount)
        budget_details.append({
            'budget_number': budget.budget_number,
            'disease': budget.disease_category.category_name if budget.disease_category else '未指定',
            'total': float(budget.total_budget),
            'remaining': float(budget.remaining_amount),
            'frozen': float(budget.frozen_amount),
            'available': available
        })
    
    is_available = total_available >= insurance_amount
    
    return {
        'available': is_available,
        'remaining': total_available,
        'frozen': total_frozen,
        'required': insurance_amount,
        'message': f'可用医保额度：{total_available:.2f}元' if is_available 
                   else f'医保预算不足！可用额度：{total_available:.2f}元，需要：{insurance_amount:.2f}元',
        'budgets': budget_details
    }


def auto_freeze_insurance_budget(patient_id, disease_category_id=None, diagnosis_text=None):
    from app.models import InsuranceBudget, DiseaseCategory
    from app.utils import generate_insurance_budget_id
    
    if disease_category_id:
        disease_category = DiseaseCategory.query.get(disease_category_id)
    elif diagnosis_text:
        disease_category = get_disease_category_by_diagnosis(diagnosis_text)
    else:
        return None, '无法确定病种'
    
    if not disease_category:
        return None, '未找到匹配的病种分类'
    
    existing_budget = InsuranceBudget.query.filter_by(
        patient_id=patient_id,
        disease_category_id=disease_category.id,
        status__in=['正常', '冻结']
    ).first()
    
    if existing_budget:
        if not existing_budget.is_frozen:
            freeze_amount = float(existing_budget.remaining_amount) - float(existing_budget.frozen_amount)
            if freeze_amount > 0:
                existing_budget.freeze_budget(freeze_amount, f'按病种自动冻结：{disease_category.category_name}')
                return existing_budget, f'医保预算已自动冻结，冻结金额：{freeze_amount:.2f}元'
        return existing_budget, '该患者已有冻结的医保预算'
    
    budget_number = generate_insurance_budget_id()
    budget_amount = float(disease_category.default_insurance_budget)
    
    budget = InsuranceBudget(
        budget_number=budget_number,
        patient_id=patient_id,
        disease_category_id=disease_category.id,
        total_budget=budget_amount,
        remaining_amount=budget_amount,
        status='正常',
        notes=f'按病种自动创建：{disease_category.category_name}'
    )
    
    from app import db
    db.session.add(budget)
    db.session.flush()
    
    if budget_amount > 0:
        budget.freeze_budget(budget_amount, f'按病种自动冻结：{disease_category.category_name}')
    
    db.session.commit()
    
    return budget, f'已自动创建并冻结医保预算，额度：{budget_amount:.2f}元'
