from django.shortcuts import render,redirect
from .models import Hydrophore,PumpType,Power,OutboundWorkOrder,RepairReturn,WorkshopExit,DistrictFieldPersonnel
from .forms import PumpTypeForm,WorkshopExitHydrophoreForm,RepairReturnForm,PowerForm,HydrophoreForm,OutboundWorkOrderForm,DistrictFieldPersonnelForm,WorkshopExitForm
from warehouses.views import handle_deletion,paginate_items,get_object_or_404,transaction,create_workshop_exit_slip
from .filters import HydrophoreFilter,HydrophoreAllFilter,OutboundWorkOrderFilter,WorkshopExitFilter,RepairReturnFilter
from django.contrib import messages
from django.db.utils import IntegrityError
from django.http import JsonResponse,HttpResponse
from openpyxl import Workbook
from account.decorators import administrator,admin
from django.db.models import Count

@admin
def pump_type(request):
    if request.method == "POST":
        form = PumpTypeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, f"*{form.data['type']}* Kayıt başarılı.")
            return redirect('pump_type')
        else:
            messages.warning(request, form.errors.as_ul())
    else:
        form = PumpTypeForm()
    context = {
        'items': PumpType.objects.all().order_by("-id"),
        'form': form
    }
    return render(request, "pump_type.html", context)

@administrator
def pump_type_delete(request, id):
    return handle_deletion(
        request,
        PumpType,
        id,
        'pump_type',
        "*{0}* Pompa Tipi başarıyla silindi.",
        "Pompa Tipi bulunamadı.",
        "*{0}* Pompa kaydı {1} tabloda kullanılıyor, silinemez."
    )

@admin
def new_power(request):
    if request.method == "POST":
        form = PowerForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, f"*{form.data['power']}* Kayıt başarılı.")
            return redirect('new_power')
        else:
            messages.warning(request, form.errors.as_ul())
    else:
        form = PowerForm()

    context = {
        'items': Power.objects.all().order_by("-id"),
        'form': form
    }
    return render(request, "power.html", context)

@administrator
def hydrophore_power_delete(request, id):
    return handle_deletion(
        request,
        Power,
        id,
        'new_power',
        "*{0}* Güç değeri başarıyla silindi.",
        "Güç değeri bulunamadı.",
        "*{0}* Güç kaydı {1} tabloda kullanılıyor, silinemez."
    )

def hydrophore_homepage(request):
    queryset = Hydrophore.objects.all().order_by("serial_number")
    
    hydrophore_filter = HydrophoreAllFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    # Tek sorguda tüm sayımları al
    location_counts = (
        Hydrophore.objects.values('location')
        .annotate(count=Count('id'))
        .order_by('location')
    )
    counts_dict = {str(item['location']): item['count'] for item in location_counts}

    context = {
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),
        'items': page_obj,
        'query_string': request.GET.urlencode(),

        # LOCATION bazlı sayımlar
        'atolye': counts_dict.get("1", 0),
        'bekleyen': counts_dict.get("2", 0),
        'elektrikci': counts_dict.get("3", 0),
        'kuyu': counts_dict.get("4", 0),
        'tamir': counts_dict.get("5", 0),
        'sifir': counts_dict.get("6", 0),
        'pert': counts_dict.get("7", 0),
    }
    return render(request, "hydrophore_homepage.html",context)

@administrator
def hydrophore_delete(request, id):
    return handle_deletion(
        request,
        Hydrophore,
        id,
        'hydrophore_homepage',
        "*{0}* Hidrofor kaydı başarıyla silindi.",
        "Hidrofor kaydı bulunamadı.",
        "*{0}* Hidrofor kaydı {1} tabloda kullanılıyor, silinemez."
    )

@administrator
def hydrophore_edit(request, pk):
    item = get_object_or_404(Hydrophore, pk=pk)

    # next'i al (GET)
    next_url = request.GET.get('next')

    if request.method == 'POST':
        form = HydrophoreForm(request.POST, instance=item)

        # next'i POST'tan tekrar al
        next_url = request.POST.get('next')

        if form.is_valid():
            item = form.save()
            messages.success(request, f"*{item.serial_number}* Hidrofor bilgileri güncellendi.")
            return redirect(next_url or 'hydrophore_homepage')
        else:
            messages.warning(
                request,
                form.errors.as_ul()
            )
    else:
        form = HydrophoreForm(instance=item)

    return render(request, 'new_hydrophore.html', {
        'form': form,
        'next': next_url
    })

@admin
def export_hydrophore(request):
    # queryset ve filtreleme
    hydrophore_list = Hydrophore.objects.select_related('engine_power', 'pump_type').all()
    hydrophore_filter = HydrophoreAllFilter(request.GET, queryset=hydrophore_list)
    filtered_list = hydrophore_filter.qs


    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title="Hidroforlar")

    # Excel başlıkları
    ws.append([
        "Seri Numarası",
        "Motor Gücü (KW)",
        "Motor Markası",
        "Pompa Tipi",
        "İlçe",
        "Mahalle",
        "Lokasyon"
    ])

    # verileri iterator ile yaz
    for obj in filtered_list.iterator(chunk_size=1000):
        ws.append([
            obj.serial_number,
            obj.engine_power.power if obj.engine_power else "",
            obj.engine_brand,
            obj.pump_type.type if obj.pump_type else "",
            obj.get_district_display(),
            obj.neighborhood,
            obj.get_location_display(),
        ])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="hidroforlar.xlsx"'

    wb.save(response)
    return response

################ İş Emirleri ################
@admin
def district_field_personnel(request, id=None):
    items = DistrictFieldPersonnel.objects.all().order_by('-id')
    page_obj = paginate_items(request, items)
    instance = get_object_or_404(DistrictFieldPersonnel, id=id) if id else None
    form = DistrictFieldPersonnelForm(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Personel bilgileri kaydedildi.")
        return redirect('district_field_personnel')

    context = {
        'total': items.count(),
        'items': page_obj,
        'form': form,
    }
    return render(request, "district_field_personnel.html", context)

def get_personnel_by_district(request):
    district = request.GET.get('district')
    if district:
        personnel = DistrictFieldPersonnel.objects.filter(district=district, is_active=True)
        data = [{"id": p.id, "name": p.full_name} for p in personnel]
        return JsonResponse({"personnel": data})
    return JsonResponse({"personnel": []})

@administrator
def district_field_personnel_delete(request, id):
    return handle_deletion(
        request,
        DistrictFieldPersonnel,
        id,
        'district_field_personnel',
        "*{0}* Personel bilgileri başarıyla silindi.",
        "Personel bilgisi bulunamadı.",
        "*{0}* Personel kaydı {1} tabloda kullanılıyor, silinemez."
    )

def search_hydrophore(request):
    serial_number = request.GET.get('serial_number', '').strip().upper()
    if not serial_number:
        return JsonResponse({'error': 'Lütfen bir seri numarası giriniz.'}, status=400)

    try:
        hydrophore = Hydrophore.objects.get(serial_number=serial_number)
        if hydrophore.location == "4":
            data = {
                'id': hydrophore.id,
                'serial_number': hydrophore.serial_number,
                'engine_power': str(hydrophore.engine_power),
                'pump_type': str(hydrophore.pump_type),
                'location': hydrophore.get_location_display(),
                'district': hydrophore.get_district_display(),
                'neighborhood' :hydrophore.neighborhood
            }
            return JsonResponse({'hydrophore': data})
        else:
           return JsonResponse({'error': f'Hidrofor Lokasyonu: *{hydrophore.get_location_display()}* --- Bu hidroforu kullanamazsınız kullanabilmeniz için lokasyonun *Arazi* veya *Sıfır* depo olması gerekiyor.'}, status=404)
    except Hydrophore.DoesNotExist:
        return JsonResponse({'error': 'Hidrofor bulunamadı!'}, status=404)

@admin
def new_outbound_work_order(request, id):
    hydrophore = get_object_or_404(Hydrophore, id=id)

    if request.method == "POST":
        form = OutboundWorkOrderForm(request.POST)
        if form.is_valid():
            
            with transaction.atomic():
                order = form.save(commit=False)
                order.mounted_hydrophore = hydrophore
                if form.data["action"] == "close":
                    hydrophore.location = "4"
                    hydrophore.district = order.district
                    hydrophore.neighborhood = order.neighborhood
                    order.status = "passive"
                    order.save()
                    create_workshop_exit_slip("hydrophore",order)
                    hydrophore.save()
                    messages.success(request, f"İş Emri Kapandı.")
                    return redirect("outbound_work_order")
                
                # Varsayılan durum
                hydrophore.location = "3"

                disassembled = order.disassembled_hydrophore
                if disassembled:
                    order.status = "passive"
                    hydrophore.location = "4"
                    hydrophore.district = order.district
                    hydrophore.neighborhood = order.neighborhood
                    disassembled.location = "2"
                    disassembled.save()
                    order.save()
                    create_workshop_exit_slip("hydrophore",order)
                    WorkshopExit.objects.create(
                        hydrophore=disassembled,
                        outbound_work_order=order,
                    )
                    messages.success(request, f"İş Emri Kapandı.")
                else:
                    order.save()
                    messages.success(request, f"İş Emri Oluşturuldu.")
                hydrophore.save()

            return redirect("outbound_work_order")

        messages.warning(
            request,
            f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
        )
    else:
        form = OutboundWorkOrderForm()

    return render(
        request,
        "new_outbound_work_order.html",
        {"form": form, "hydrophore": hydrophore}
    )

def all_outbound_work_order(request):
    queryset = OutboundWorkOrder.objects.filter(status="passive").order_by('-id')
    hydrophore_filter = OutboundWorkOrderFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)
    
    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "all_outbound_work_order.html",contex)

@admin
def outbound_work_order_edit(request,pk):
    item = get_object_or_404(OutboundWorkOrder, pk=pk)
    if request.method == 'POST':
        form = OutboundWorkOrderForm(request.POST, instance=item)
        if form.is_valid():
            with transaction.atomic():
                order = form.save(commit=False)
                disassembled = order.disassembled_hydrophore
                mounted = order.mounted_hydrophore
                if form.data["action"] == "close":
                    mounted.location = "4"
                    mounted.district = order.district
                    mounted.neighborhood = order.neighborhood
                    order.status = "passive"
                    order.save()
                    mounted.save()
                    create_workshop_exit_slip("hydrophore",order)
                    messages.success(request, f"İş Emri Kapandı.")
                    return redirect("outbound_work_order")
                
                if disassembled:
                    order.status = "passive"
                    mounted.location = "4"
                    mounted.district = order.district
                    mounted.neighborhood = order.neighborhood
                    disassembled.location = "2"
                    mounted.save()
                    disassembled.save()
                    order.save()
                    create_workshop_exit_slip("hydrophore",order)
                    WorkshopExit.objects.create(
                        hydrophore=disassembled,
                        outbound_work_order=order,
                    )
                    messages.success(request, f"İş Emri Kapandı.")
                else:
                    order.save()
                    messages.success(request, f"İş Emri Güncellendi.")
                order.save()

            return redirect("outbound_work_order")

        messages.warning(
            request,
            f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
        )
    else:
        form = OutboundWorkOrderForm(instance=item)
    return render(
        request,
        "new_outbound_work_order.html",
        {"form": form, "hydrophore": item.mounted_hydrophore, "form_edit":True}
    )

def outbound_work_order(request):
    queryset = OutboundWorkOrder.objects.filter(status="active").order_by('-id')
    if request.method == "POST":
        hydrophore = Hydrophore.objects.filter(serial_number=request.POST.get("hydropore").upper().strip()).first()
        if not hydrophore:
            messages.warning(request, "Bu Hidrofor numarası bulunamadı.")
            return redirect("outbound_work_order")

        if hydrophore.location not in ["1", "6"]:
            messages.info(request, f"Bu hidroforun mevcut lokasyonu: {hydrophore.get_location_display()}")
        else:
            return redirect("new_outbound_work_order", id=hydrophore.id)
    
    hydrophore_filter = OutboundWorkOrderFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "outbound_work_order.html",contex)

@administrator
def outbound_work_order_delete(request, id):
    return handle_deletion(
        request,
        OutboundWorkOrder,
        id,
        'outbound_work_order',
        "*{0}* İş Emri Kaydı başarıyla silindi.",
        "İş Emri kaydı bulunamadı.",
        "*{0}* İş Emri kaydı {1} tabloda kullanılıyor, silinemez."
    )

@admin
def export_outbound_work_order(request):
    # queryset ve filtreleme
    work_orders = OutboundWorkOrder.objects.select_related(
        'disassembled_hydrophore', 'mounted_hydrophore', 'district_personnel'
    ).all()

    # Status filtresi: active / passive
    status_filter = request.GET.get('status_filter')
    if status_filter == "active":
        work_orders = work_orders.filter(status="active")
    elif status_filter == "passive":
        work_orders = work_orders.filter(status="passive")

    work_order_filter = OutboundWorkOrderFilter(request.GET, queryset=work_orders)
    filtered_list = work_order_filter.qs


    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title="Çıkış İş Emirleri")

    # Excel başlıkları
    ws.append([
        "Çıkış Fişi No",
        "Sökülen Hidrofor",
        "Takılan Hidrofor",
        "Demontaj Tarihi",
        "İlçe",
        "Mahalle",
        "Saha Personeli",
        "Oluşturulma Tarihi",
        "Açıklama"
    ])

    for obj in filtered_list.iterator(chunk_size=1000):
        ws.append([
            obj.dispatch_slip_number,
            str(obj.disassembled_hydrophore) if obj.disassembled_hydrophore else "",
            str(obj.mounted_hydrophore) if obj.mounted_hydrophore else "",
            obj.disassembled_date.strftime("%Y-%m-%d") if obj.disassembled_date else "",
            obj.get_district_display(),
            obj.neighborhood,
            str(obj.district_personnel) if obj.district_personnel else "",
            obj.created_at.strftime("%Y-%m-%d %H:%M") if obj.created_at else "",
            obj.comment
        ])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="cikis_is_emirleri.xlsx"'

    wb.save(response)
    return response

def workshop_exit(request):
    queryset = WorkshopExit.objects.filter(status="active").order_by('-id')
    
    hydrophore_filter = WorkshopExitFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)
    
    if request.method == "POST":
        form = WorkshopExitHydrophoreForm(request.POST)
        if form.is_valid():
            items = form.save(commit=False)
            items.location = "2"  
            items.save()
            WorkshopExit.objects.create(
                hydrophore = items,
            )
            messages.success(request, f"{items.serial_number} Hidrofor Kaydı yapıldı. İş Emri Oluşturuldu.")
            return redirect("workshop_exit")
        else:
            messages.warning(request,f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}")
    else:
        form = WorkshopExitHydrophoreForm()

    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
        'form' : form
    }
    return render(request, "workshop_exit.html",contex)

@admin
def workshop_exit_edit(request, pk):
    item = get_object_or_404(WorkshopExit, pk=pk)
    if request.method == 'POST':
        form = WorkshopExitForm(request.POST, instance=item)
        if form.is_valid():
            order = form.save(commit=False)
            hydrophore = order.hydrophore
            hydrophore.location = "5" #Tamirde
            order.status = "passive"
            hydrophore.save()
            order.save()
            RepairReturn.objects.create(
                        hydrophore=hydrophore,
                        workshop_exit=order,
                    )
            messages.success(request, f"{item.hydrophore} Hidrofor tamire gönderildi.")
            return redirect('workshop_exit')
        else:
            messages.warning(
            request,
            f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
        )
    else:
        form = WorkshopExitForm(instance=item)
    return render(request, 'workshop_exit_edit.html', {'form': form,'workshop':item})

@administrator
def workshop_exit_delete(request, id):
    instance = get_object_or_404(WorkshopExit, id=id)
    # Eğer iş emri YOKSA
    if not instance.outbound_work_order:
        messages.warning(request,f"Bu hidrofor yeni kayıt olarak eklendiğinden dolayı geri alınamamaktadır. .")
        return redirect('workshop_exit')
    try:
        instance.delete()
        messages.success(
            request, 
            f"*{instance.hydrophore}* Demontaj Edilen Hidrofor kaydı başarıyla silindi. \nİş emirleri sekmesine yönlendirildiniz, mevcut iş emri üzerinden işlemlere devam edebilirsiniz."
        )
    except ValueError as e:  # WorkshopExit.delete() tarafından fırlatılan hata
        messages.warning(request, str(e))
        return redirect('workshop_exit')
    except Exception as e:  # Diğer olası hatalar
        messages.warning(request, f"Hidrofor kaydı silinirken bir hata oluştu: {str(e)}")
    
    # Silme sonrası yönlendirme (örnek: liste sayfasına)
    return redirect('outbound_work_order')

def all_workshop_exit(request):
    queryset = WorkshopExit.objects.filter(status="passive").order_by('-workshop_dispatch_slip_number')
    
    hydrophore_filter = WorkshopExitFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)
    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "all_workshop_exit.html",contex)

def repair_return(request):
    queryset = RepairReturn.objects.filter(status="active").order_by('-id')
    hydrophore_filter = RepairReturnFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "repair_return.html",contex)

@administrator
def repair_return_delete(request, id):
    return handle_deletion(
        request,
        RepairReturn,
        id,
        'workshop_exit',
        "*{0}* Tamire Gelen Hidrofor kaydı başarıyla silindi. \n Tamire Gidecek İş Emirleri sekmesine yönlendirildiniz mevcut iş emri üzerinden işlemlere devam edebilirsiniz.",
        "Hidrofor kaydı bulunamadı.",
        "*{0}* Hidrofor kaydı {1} tabloda kullanılıyor, silinemez."
    )

@admin
def repair_return_edit(request, pk):
    item = get_object_or_404(RepairReturn, pk=pk)
    if request.method == 'POST':

        form = RepairReturnForm(request.POST, instance=item)
        if form.is_valid():
            order = form.save(commit=False)
            hydrophore = order.hydrophore
            action = request.POST.get("action")
            if action == "pert":
                hydrophore.location = "7"
            elif action == "workshop":
                hydrophore.location = "1"
                hydrophore.district = None
                hydrophore.neighborhood = None

            order.status = "passive"
            hydrophore.save()
            order.save()
            messages.success(request, f"{item.hydrophore} Hidrofor ilgili depoya gönderildi.")
            return redirect('repair_return')
        else:
            messages.warning(
            request,
            f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
        )
    else:
        form = RepairReturnForm(instance=item)
    return render(request, 'repair_return_edit.html', {'form': form,'repair':item})

def all_repair_return(request):
    queryset = RepairReturn.objects.filter(status="passive").order_by('-id')
    hydrophore_filter = RepairReturnFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': queryset.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "all_repair_return.html",contex)

def go_back_repair_return(request, pk):
    item = get_object_or_404(RepairReturn, pk=pk)
    hydrophore = item.hydrophore
    if hydrophore.location in ["1","7"]:
        item.status = "active"
        item.repair_return_slip_number = None
        item.repair_return_date = None
        hydrophore.location = "5"
        item.save()
        hydrophore.save()
        return redirect("repair_return")
    else:
        messages.warning(request,f"Tamirden gelen iş emri geri alınamaz. Hidrofor *{hydrophore.get_location_display()}*")
    return redirect("all_repair_return")
    
######## Depolar ###########################
def workshop_stock(request):
    queryset = Hydrophore.objects.filter(location="1").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    if request.method == "POST":
        form = HydrophoreForm(request.POST)
        if form.is_valid():
            try:
                item = form.save()
                messages.success(
                    request,
                    f'*{item}* Hidrofor kaydı başarılı bir şekilde oluşturuldu.'
                )
                return redirect('workshop_stock')
            except IntegrityError:
                messages.warning(
                    request,
                    'Bu seri numarası daha önce kullanılmış.'
                )
        else:
            messages.warning(
                request,
                f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
            )
    else:
        form = HydrophoreForm()
    
    contex = {
        'form' : form,
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/workshop_stock.html",contex)

def repair_stock(request):
    queryset = Hydrophore.objects.filter(location="2").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/repair_stock.html",contex)

def repair_list(request):
    queryset = Hydrophore.objects.filter(location="5").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/repair_list.html",contex)

def field_stock(request):
    queryset = Hydrophore.objects.filter(location="4").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)
    if request.method == "POST":
        form = HydrophoreForm(request.POST)
        if form.is_valid():
            try:
                item = form.save(commit=False)
                item.location = "4"
                item.save()
                messages.success(
                    request,
                    f'*{item}* Hidrofor kaydı başarılı bir şekilde oluşturuldu.'
                )
                return redirect('field_stock')
            except IntegrityError:
                messages.warning(
                    request,
                    'Bu seri numarası daha önce kullanılmış.'
                )
        else:
            messages.warning(
                request,
                f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
            )
    else:
        form = HydrophoreForm()
    
    contex = {
        'form' : form,
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/field_stock.html",contex)

def electrical_stock(request):
    queryset = Hydrophore.objects.filter(location="3").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    contex = {
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/electrical_stock.html",contex)

def new_stock(request):
    queryset = Hydrophore.objects.filter(location="6").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    if request.method == "POST":
        form = HydrophoreForm(request.POST)
        if form.is_valid():
            try:
                item = form.save(commit=False)
                item.location = "6"
                item.save()
                messages.success(
                    request,
                    f'*{item}* Hidrofor kaydı başarılı bir şekilde oluşturuldu.'
                )
                return redirect('new_stock')
            except IntegrityError:
                messages.warning(
                    request,
                    'Bu seri numarası daha önce kullanılmış.'
                )
        else:
            messages.warning(
                request,
                f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
            )
    else:
        form = HydrophoreForm()
    
    contex = {
        'form' : form,
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/new_stock.html",contex)

def scrap_stock(request):
    queryset = Hydrophore.objects.filter(location="7").order_by("serial_number")
    
    hydrophore_filter = HydrophoreFilter(request.GET, queryset=queryset)
    filtered_qs = hydrophore_filter.qs
    
    page_obj = paginate_items(request, filtered_qs)

    if request.method == "POST":
        form = HydrophoreForm(request.POST)
        if form.is_valid():
            try:
                item = form.save(commit=False)
                item.location = "7"
                item.save()
                messages.success(
                    request,
                    f'*{item}* Hidrofor kaydı başarılı bir şekilde oluşturuldu.'
                )
                return redirect('workshop_stock')
            except IntegrityError:
                messages.warning(
                    request,
                    'Bu seri numarası daha önce kullanılmış.'
                )
        else:
            messages.warning(
                request,
                f"Formda hatalar var. Lütfen kontrol edin: {form.errors.as_ul()}"
            )
    else:
        form = HydrophoreForm()
    
    contex = {
        'form' : form,
        'filter': hydrophore_filter,
        'total': filtered_qs.count(),  
        'items': page_obj, 
        'query_string': request.GET.urlencode(),
    }
    return render(request, "warehouse/scrap_stock.html",contex)

######## Rapor ###########################
@admin
def hydrophore_report(request):
    context = {}

    if request.method == "POST":
        number = request.POST.get("number").strip().upper()

        try:
            hydrophore = Hydrophore.objects.get(serial_number=number)

            rows = []

            # 🔹 1. OUTBOUND KAYITLAR
            outbound_qs = OutboundWorkOrder.objects.filter(
                mounted_hydrophore=hydrophore
            ) | OutboundWorkOrder.objects.filter(
                disassembled_hydrophore=hydrophore
            )

            outbound_qs = outbound_qs.distinct().order_by('-dispatch_date')

            for o in outbound_qs:

                workshop = WorkshopExit.objects.filter(
                    outbound_work_order=o,hydrophore=o.disassembled_hydrophore
                ).first()

                repair = None
                if workshop:
                    repair = RepairReturn.objects.filter(
                        workshop_exit=workshop
                    ).first()

                row = {
                    "outbound_no": o.dispatch_slip_number ,
                    "outbound_district" : o.get_district_display(),
                    "outbound_neighborhood" : o.neighborhood,
                    "outbound_date": o.dispatch_date,

                    "workshop_no": None,
                    "workshop_date": None,
                    "workshop_status": None,

                    "repair_no": None,
                    "repair_date": None,
                    "repair_status": None,
                }

                # 🔸 DEMONTAJ VARSA → süreç devam eder
                if o.disassembled_hydrophore == hydrophore:

                    if workshop:
                        if workshop.status == "active":
                            row["workshop_status"] = "Atölyede Tamir Bekliyor"
                        else:
                            row["workshop_no"] = workshop.workshop_dispatch_slip_number
                            row["workshop_date"] = workshop.workshop_dispatch_date

                    if repair:
                        if repair.status == "active":
                            row["repair_status"] = "Tamir Ediliyor"
                        else:
                            row["repair_no"] = repair.repair_return_slip_number
                            row["repair_date"] = repair.repair_return_date

                # 🔸 SADECE MONTAJ
                else:
                    row["workshop_status"] = "Montaj Yapıldı"

                rows.append(row)

            # 🔹 2. OUTBOUND YOK AMA WORKSHOP VAR
            workshop_qs = WorkshopExit.objects.filter(
                hydrophore=hydrophore,
                outbound_work_order__isnull=True
            )

            for w in workshop_qs:

                repair = RepairReturn.objects.filter(
                    workshop_exit=w
                ).first()

                row = {
                    "outbound_no": None,
                    "outbound_district" : None,
                    "outbound_neighborhood" : None,
                    "outbound_date": None,

                    "workshop_no": None,
                    "workshop_date": None,
                    "workshop_status": None,

                    "repair_no": None,
                    "repair_date": None,
                    "repair_status": None,
                }

                # 🔸 WORKSHOP DURUMU
                if w.status == "active":
                    row["workshop_status"] = "Atölyede Tamir Bekliyor"
                else:
                    row["workshop_no"] = w.workshop_dispatch_slip_number
                    row["workshop_date"] = w.workshop_dispatch_date

                # 🔸 REPAIR
                if repair:
                    if repair.status == "active":
                        row["repair_status"] = "Tamir Ediliyor"
                    else:
                        row["repair_no"] = repair.repair_return_slip_number
                        row["repair_date"] = repair.repair_return_date

                rows.append(row)

            context.update({
                "hydrophore": hydrophore,
                "rows": rows
            })

        except Hydrophore.DoesNotExist:
            messages.warning(request,"Hidrofor bulunamadı")

    return render(request, "report_hydrophore.html", context)