
import requests
import pandas as pd
from geopy.distance import geodesic
from datetime import datetime
import xml.etree.ElementTree as ET
import folium
from urllib.parse import quote

# 1️⃣ Kakao API 설정
KAKAO_API_KEY = "여기에_본인_Kakao_API_입력"
SEOUL_API_KEY = "여기에_서울_API_키"

# Kakao: 키워드 → 좌표
def get_coords_by_keyword(keyword):
    encoded = quote(str(keyword))
    url = f"https://dapi.kakao.com/v2/local/search/keyword.json?query={encoded}"
    headers = {
        "Authorization": f"KakaoAK {KAKAO_API_KEY}",
        "Content-Type": "application/json;charset=utf-8"
    }
    response = requests.get(url, headers=headers)
    result = response.json()
    if result.get("documents"):
        coords = result["documents"][0]
        return float(coords["y"]), float(coords["x"])
    return None

# Kakao: 도로명주소 → 좌표
def get_coords_by_address(address):
    encoded = quote(str(address))
    url = f"https://dapi.kakao.com/v2/local/search/address.json?query={encoded}"
    headers = {
        "Authorization": f"KakaoAK {KAKAO_API_KEY}",
        "Content-Type": "application/json;charset=utf-8"
    }
    response = requests.get(url, headers=headers)
    result = response.json()
    if result.get("documents"):
        coords = result["documents"][0]["address"]
        return float(coords["y"]), float(coords["x"])
    return None

# 입력 반복
coords = None
while coords is None:
    print("\n📌 위치 입력 방법을 선택하세요:")
    print("1. 도로명 주소 (예: 서울 중구 세종대로 110)")
    print("2. 장소명/지명 (예: 숙명여대, 응암역)")
    choice = input("👉 입력 (1 또는 2): ")

    if choice == "1":
        address = input("🏠 도로명 주소를 입력하세요: ")
        coords = get_coords_by_address(address)
    elif choice == "2":
        keyword = input("📍 장소명을 입력하세요: ")
        coords = get_coords_by_keyword(keyword)
    else:
        print("❌ 잘못된 선택입니다. 1 또는 2를 입력해주세요.")
        continue

    if coords:
        start_lat, start_lng = coords
        print(f"\n✅ 위치 좌표 저장 완료:")
        print(f"📍 위도: {start_lat}")
        print(f"📍 경도: {start_lng}")
    else:
        print("🚫 좌표를 찾을 수 없습니다. 다시 시도하세요.")

# 반경 설정
try:
    walk_minutes = int(input("⏱ 도보 몇 분 이내 정류장을 찾을까요? (예: 15): "))
    while True:
        print("\n🚶 걷는 속도를 선택하세요:")
        print("1. 느린 걸음 (시속 3.5km)")
        print("2. 보통 걸음 (시속 4.8km)")
        print("3. 빠른 걸음 (시속 6.0km)")
        speed_choice = input("👉 입력 (1 / 2 / 3): ")
        if speed_choice == "1": speed_kmh = 3.5; break
        elif speed_choice == "2": speed_kmh = 4.8; break
        elif speed_choice == "3": speed_kmh = 6.0; break
        else: print("❌ 잘못된 선택입니다.")
    walk_radius_km = walk_minutes * (speed_kmh / 60)
except:
    print("❌ 숫자 오류: 반경 1.2km 기본 설정")
    walk_radius_km = 1.2

# 버스정류장 검색 (Kakao category API)
def get_bus_stops_by_coords(lat, lng, radius=1000):
    url = "https://dapi.kakao.com/v2/local/search/category.json"
    headers = {"Authorization": f"KakaoAK {KAKAO_API_KEY}"}
    params = {
        "category_group_code": "SW8",
        "x": lng,
        "y": lat,
        "radius": radius,
        "sort": "distance"
    }
    res = requests.get(url, headers=headers, params=params).json()
    return [{
        "name": doc["place_name"],
        "lat": float(doc["y"]),
        "lng": float(doc["x"]),
        "arsId": doc["id"][-5:]
    } for doc in res.get("documents", [])]

# 버스 도착 정보
def get_arriving_buses_by_station(ars_id):
    url = "http://ws.bus.go.kr/api/rest/stationinfo/getStationByUid"
    params = {"serviceKey": SEOUL_API_KEY, "arsId": ars_id}
    res = requests.get(url, params=params)
    tree = ET.fromstring(res.content)
    return [{"busNo": i.findtext("rtNm"), "routeId": i.findtext("busRouteId")} for i in tree.iter("itemList")]

# 노선 정류장 중 '역' 포함 정류장
def get_subway_stations_on_route(route_id):
    url = "http://ws.bus.go.kr/api/rest/busRouteInfo/getStaionByRoute"
    params = {"serviceKey": SEOUL_API_KEY, "busRouteId": route_id}
    res = requests.get(url, params=params)
    tree = ET.fromstring(res.content)
    return [i.findtext("stationNm") for i in tree.iter("itemList") if "역" in i.findtext("stationNm")]

# 막차 시간 (임의)
def get_bus_last_time(route_id):
    return "01:20"  # API 제공 안 되는 경우 예시

# 실제 실행
start_location = (start_lat, start_lng)
radius_m = int(walk_radius_km * 1000)
bus_stops = get_bus_stops_by_coords(*start_location, radius=radius_m)
print(f"✅ 반경 {walk_radius_km:.2f}km 내 정류장 수: {len(bus_stops)}개")

now = datetime.strptime("00:45", "%H:%M")
results = []
for stop in bus_stops[:5]:  # 속도 제한
    ars_id = stop["arsId"]
    buses = get_arriving_buses_by_station(ars_id)
    for bus in buses:
        try:
            bus_time = datetime.strptime(get_bus_last_time(bus["routeId"]), "%H:%M")
            if bus_time > now:
                stations = get_subway_stations_on_route(bus["routeId"])
                results.append({
                    "정류장": stop["name"],
                    "버스": bus["busNo"],
                    "버스막차": bus_time.strftime("%H:%M"),
                    "지하철역": stations[:3]
                })
        except:
            continue

df = pd.DataFrame(results)
print("✅ 도착지 기준 심야 가능한 버스:")
print(df)

# 지도 시각화
m = folium.Map(location=start_location, zoom_start=15)
folium.Marker(start_location, tooltip="출발지 ❄️", icon=folium.Icon(color="lightblue")).add_to(m)
for stop in bus_stops:
    folium.Marker(
        [stop["lat"], stop["lng"]],
        tooltip=stop["name"],
        icon=folium.Icon(color="blue", icon="bus", prefix="fa")
    ).add_to(m)
m
