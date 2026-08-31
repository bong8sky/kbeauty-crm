from django.shortcuts import render
from .models import UploadedCSV
from .services.csv_analyzer import extract_csv_meta
from .services.recommender import recommend_with_gpt

def upload_csv(request):
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        try:
            # DB에 파일 저장
            uploaded = UploadedCSV.objects.create(
                file=csv_file,
                original_name=csv_file.name,
            )

            # 저장된 파일 경로로 분석
            meta, _ = extract_csv_meta(uploaded.file.path)
            recommendation = recommend_with_gpt(meta)

            # 추천 결과도 DB에 저장
            uploaded.recommendation = recommendation
            uploaded.save()

            return render(request, 'customers/result.html', {
                'meta': meta,
                'recommendation': recommendation,
                'file_name': csv_file.name,
                'file_path': uploaded.file.url,
            })
        except Exception as e:
            return render(request, 'customers/upload.html', {'error': str(e)})

    return render(request, 'customers/upload.html')


def ai_recommend(request):
    return render(request, 'customers/AI-recommend.html')

def dashboard(request):
    return render(request, 'customers/dashboard.html')

def opinion(request):
    return render(request, 'customers/opinion.html')

def segment(request):
    return render(request, 'customers/segment.html')

def single_customer(request):
    return render(request, 'customers/single-customer.html')