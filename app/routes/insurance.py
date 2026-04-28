from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.insurance import insurance
from app import db
from app.models import InsuranceBudget, DiseaseCategory, Patient, InsuranceTransaction, Hospitalization
from app.utils import generate_insurance_budget_id, generate_insurance_transaction_id
from datetime import datetime, date, timedelta


@insurance.route('/')
@insurance.route('/list')
@login_required
def list_budgets():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status', '')
    patient_name = request.args.get('patient_name', '')
    
    query = InsuranceBudget.query
    
    if status:
        query = query.filter_by(status=status)
    
    if patient_name:
        query = query.join(Patient).filter(Patient.name.contains(patient_name))
    
    pagination = query.order_by(InsuranceBudget.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['正常', '冻结', '已完成', '已取消']
    
    return render_template('insurance/list.html',
                          title='医保预算列表',
                          budgets=pagination.items,
                          pagination=pagination,
                          statuses=statuses,
                          current_status=status,
                          patient_name=patient_name)


@insurance.route('/<int:budget_id>')
@login_required
def view_budget(budget_id):
    budget = InsuranceBudget.query.get_or_404(budget_id)
    transactions = InsuranceTransaction.query.filter_by(
        budget_id=budget_id
    ).order_by(InsuranceTransaction.created_at.desc()).all()
    
    return render_template('insurance/view.html',
                          title='医保预算详情',
                          budget=budget,
                          transactions=transactions)


@insurance.route('/add', methods=['GET', 'POST'])
@login_required
def add_budget():
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        disease_category_id = request.form.get('disease_category_id')
        hospitalization_id = request.form.get('hospitalization_id') or None
        
        disease_category = DiseaseCategory.query.get(disease_category_id)
        
        if not disease_category:
            flash('请选择病种分类', 'warning')
            return redirect(url_for('insurance.add_budget'))
        
        budget_number = generate_insurance_budget_id()
        
        total_budget = float(request.form.get('total_budget', disease_category.default_insurance_budget))
        
        existing_budget = InsuranceBudget.query.filter_by(
            patient_id=patient_id,
            disease_category_id=disease_category_id,
            status__in=['正常', '冻结']
        ).first()
        
        if existing_budget:
            flash(f'患者已有该病种的医保预算：{existing_budget.budget_number}', 'warning')
            return redirect(url_for('insurance.view_budget', budget_id=existing_budget.id))
        
        budget = InsuranceBudget(
            budget_number=budget_number,
            patient_id=patient_id,
            disease_category_id=disease_category_id,
            hospitalization_id=hospitalization_id,
            total_budget=total_budget,
            remaining_amount=total_budget,
            status='正常',
            start_date=datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date() if request.form.get('start_date') else date.today(),
            end_date=datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date() if request.form.get('end_date') else None,
            notes=request.form.get('notes')
        )
        
        db.session.add(budget)
        db.session.commit()
        
        flash(f'医保预算已创建，预算单号：{budget_number}，总额度：{total_budget:.2f}元', 'success')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    patients = Patient.query.filter_by(is_active=True).all()
    disease_categories = DiseaseCategory.query.filter_by(is_active=True).all()
    hospitalizations = Hospitalization.query.filter_by(status='住院中').all()
    
    return render_template('insurance/add.html',
                          title='创建医保预算',
                          patients=patients,
                          disease_categories=disease_categories,
                          hospitalizations=hospitalizations)


@insurance.route('/<int:budget_id>/freeze', methods=['POST'])
@login_required
def freeze_budget(budget_id):
    budget = InsuranceBudget.query.get_or_404(budget_id)
    
    if budget.status != '正常':
        flash('只有正常状态的预算可以冻结', 'warning')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    amount = float(request.form.get('amount', 0))
    reason = request.form.get('reason', '按病种冻结')
    
    if amount <= 0:
        amount = float(budget.remaining_amount) - float(budget.frozen_amount)
    
    if not budget.freeze_budget(amount, reason):
        flash(f'冻结失败，可用额度不足', 'danger')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    db.session.commit()
    
    flash(f'医保预算已冻结，冻结金额：{amount:.2f}元', 'success')
    return redirect(url_for('insurance.view_budget', budget_id=budget.id))


@insurance.route('/<int:budget_id>/unfreeze', methods=['POST'])
@login_required
def unfreeze_budget(budget_id):
    budget = InsuranceBudget.query.get_or_404(budget_id)
    
    if not budget.is_frozen:
        flash('该预算未被冻结', 'warning')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    amount = float(request.form.get('amount', 0))
    
    if amount <= 0:
        amount = float(budget.frozen_amount)
    
    if not budget.unfreeze_budget(amount):
        flash(f'解冻失败，冻结金额不足', 'danger')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    db.session.commit()
    
    flash(f'医保预算已解冻，解冻金额：{amount:.2f}元', 'success')
    return redirect(url_for('insurance.view_budget', budget_id=budget.id))


@insurance.route('/<int:budget_id>/adjust', methods=['POST'])
@login_required
def adjust_budget(budget_id):
    budget = InsuranceBudget.query.get_or_404(budget_id)
    
    adjust_amount = float(request.form.get('adjust_amount', 0))
    reason = request.form.get('reason', '')
    
    if adjust_amount == 0:
        flash('调整金额不能为0', 'warning')
        return redirect(url_for('insurance.view_budget', budget_id=budget.id))
    
    original_remaining = float(budget.remaining_amount)
    budget.total_budget = float(budget.total_budget) + adjust_amount
    budget.remaining_amount = float(budget.remaining_amount) + adjust_amount
    
    transaction = InsuranceTransaction(
        transaction_number=generate_insurance_transaction_id(),
        budget_id=budget.id,
        transaction_type='预算调整',
        amount=adjust_amount,
        balance_before=original_remaining,
        balance_after=budget.remaining_amount,
        description=reason,
        operator_id=current_user.id
    )
    
    db.session.add(transaction)
    db.session.commit()
    
    action = '增加' if adjust_amount > 0 else '减少'
    flash(f'医保预算已{action}，{action}金额：{abs(adjust_amount):.2f}元', 'success')
    return redirect(url_for('insurance.view_budget', budget_id=budget.id))


@insurance.route('/patient/<int:patient_id>')
@login_required
def patient_budgets(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    budgets = InsuranceBudget.query.filter_by(
        patient_id=patient_id
    ).order_by(InsuranceBudget.created_at.desc()).all()
    
    return render_template('insurance/patient_budgets.html',
                          title=f'患者医保预算',
                          patient=patient,
                          budgets=budgets)


@insurance.route('/check_available', methods=['POST'])
@login_required
def check_available():
    patient_id = request.form.get('patient_id')
    disease_category_id = request.form.get('disease_category_id')
    amount = float(request.form.get('amount', 0))
    
    budget = InsuranceBudget.query.filter_by(
        patient_id=patient_id,
        disease_category_id=disease_category_id,
        status='正常'
    ).first()
    
    if not budget:
        return {'available': False, 'message': '未找到该患者的医保预算'}
    
    available = float(budget.remaining_amount) - float(budget.frozen_amount)
    is_available = available >= amount
    
    return {
        'available': is_available,
        'remaining': available,
        'frozen': float(budget.frozen_amount),
        'total': float(budget.total_budget),
        'message': f'可用额度：{available:.2f}元' if is_available else f'可用额度不足，当前可用：{available:.2f}元，需要：{amount:.2f}元'
    }
