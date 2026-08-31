from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from customers.models import CustomerSegment

@login_required
def index(request):
    return render(request, 'index.html')


@login_required
def index(request):
    # 이탈위험 고객 수 (rfm_grade가 churn_risk인 고객)
    churn_count = CustomerSegment.objects.filter(rfm_grade='churn_risk').count()

    context = {
        'churn_count': churn_count,
    }
    return render(request, 'index.html', context)