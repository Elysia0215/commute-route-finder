
# 🔄 최종 통합 코드
# 설명: 출발지와 도착지를 입력받아, 지정 시간 이후 심야 이용 가능한 버스를 탐색하고 시각화하는 시스템
# 기능: 좌표 변환, 반경 정류장 조회, 실시간 버스도착정보, 막차 시간 비교, folium + matplotlib 시각화

import requests
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime
from geopy.distance import geodesic
import folium
import matplotlib.pyplot as plt

# 🔑 API KEY 설정
SEOUL_API_KEY = "7554455672636f3035334e41544f71"
SEOUL_API_KEY_P = "72494f4e50636f3035325a44615970"
KAKAO_API_KEY = "ff215eafa34ba7d350933e9445d3f8f4"

# 1️⃣ 주소 또는 키워드 → 좌표 변환
def get_coords_by_address(address):
    url = "https://dapi.kakao.com/v2/local/search/address.json"
    headers = {"Authorization": f"KakaoAK {KAKAO_API_KEY}"}
    params = {"query": address}
    response = requests.get(url, headers=headers, params=params)
    result = response.json()
    if result.get('documents'):
        coords = result['documents'][0]['address']
        return float(coords['y']), float(coords['x'])
    return None

def get_coords_by_keyword(keyword):
    url = "https://dapi.kakao.com/v2/local/search/keyword.json"
    headers = {"Authorization": f"KakaoAK {KAKAO_API_KEY}"}
    params = {"query": keyword}
    response = requests.get(url, headers=headers, params=params)
    result = response.json()
    if result.get("documents"):
        coords = result["documents"][0]
        return float(coords["y"]), float(coords["x"])
    return None

# 2️⃣ 반경 내 버스정류장 조회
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
    res = requests.get(url, headers=headers, params=params)
    results = []
    for doc in res.json().get("documents", []):
        results.append({
            "name": doc["place_name"],
            "lat": float(doc["y"]),
            "lng": float(doc["x"]),
            "arsId": doc.get("id")[-5:]
        })
    return results

# 3️⃣ 버스 도착정보 조회
def get_arriving_buses_by_station(ars_id):
    url = "http://ws.bus.go.kr/api/rest/stationinfo/getStationByUid"
    params = {
        "serviceKey": SEOUL_API_KEY_P,
        "arsId": ars_id
    }
    res = requests.get(url, params=params)
    tree = ET.fromstring(res.content)
    buses = []
    for item in tree.iter("itemList"):
        bus_no = item.findtext("rtNm")
        route_id = item.findtext("busRouteId")
        buses.append({"busNo": bus_no, "routeId": route_id})
    return buses

# 4️⃣ 노선 경유 정류장 중 '역' 포함된 정류장 찾기
def get_subway_stations_on_route(route_id):
    url = "http://ws.bus.go.kr/api/rest/busRouteInfo/getStaionByRoute"
    params = {
        "serviceKey": SEOUL_API_KEY,
        "busRouteId": route_id
    }
    res = requests.get(url, params=params)
    tree = ET.fromstring(res.content)
    stations = []
    for item in tree.iter("itemList"):
        name = item.findtext("stationNm")
        if "역" in name:
            stations.append(name)
    return stations

# 5️⃣ 막차시간 추정 (현재 API 미제공 → 임의설정)
def get_bus_last_time(route_id):
    return "23:59"

# ✅ 메인 실행
def main(start_keyword, end_keyword, walk_minutes, speed_level, time_str):
    speed_map = {"1": 3.5, "2": 4.8, "3": 6.0}
    speed_kmh = speed_map.get(speed_level, 4.8)
    walk_radius_km = walk_minutes * (speed_kmh / 60)
    walk_radius_m = walk_radius_km * 1000
    print(f"✅ 도보 {walk_minutes}분 → 반경 {walk_radius_km:.2f}km")

    # 좌표 변환
    start_lat, start_lng = get_coords_by_keyword(start_keyword)
    end_lat, end_lng = get_coords_by_keyword(end_keyword)

    print(f"📍 출발지 좌표: {start_lat}, {start_lng}")
    print(f"📍 도착지 좌표: {end_lat}, {end_lng}")
    print(f"📏 출발지 ↔ 도착지 직선 거리: {geodesic((start_lat, start_lng), (end_lat, end_lng)).km:.2f}km")

    # 정류장 검색
    start_stops = get_bus_stops_by_coords(start_lat, start_lng, radius=walk_radius_m)
    end_stops = get_bus_stops_by_coords(end_lat, end_lng, radius=walk_radius_m)
    print(f"✅ 출발지 반경 내 정류장 수: {len(start_stops)}개")
    print(f"✅ 도착지 반경 내 정류장 수: {len(end_stops)}개")

    # 지도 생성
    m = folium.Map(location=(end_lat, end_lng), zoom_start=14)
    for stop in start_stops + end_stops:
        folium.Marker(
            location=(stop["lat"], stop["lng"]),
            popup=stop["name"],
            icon=folium.Icon(color="blue", icon="info-sign")
        ).add_to(m)
    m.save("bus_stops_map.html")
    print("✅ 지도 저장 완료 (bus_stops_map.html)")

    # 버스 막차 필터링
    results = []
    now = datetime.strptime(time_str, "%H:%M")

    for stop in end_stops:
        ars_id = stop["arsId"]
        buses = get_arriving_buses_by_station(ars_id)

        for bus in buses:
            route_id = bus["routeId"]
            bus_no = bus["busNo"]
            last_time = get_bus_last_time(route_id)
            try:
                bus_time = datetime.strptime(last_time, "%H:%M")
                if bus_time > now:
                    stations = get_subway_stations_on_route(route_id)
                    results.append({
                        "정류장": stop["name"],
                        "버스": bus_no,
                        "버스막차": last_time,
                        "지하철역": stations[:3]
                    })
            except:
                continue

    df = pd.DataFrame(results)
    print("✅ 도착지 기준 심야 가능한 버스:")
    print(df)

    # 시각화
    if not df.empty:
        plt.figure(figsize=(10, 5))
        plt.bar(df["버스"], [int(t[:2])*60 + int(t[3:5]) for t in df["버스막차"]])
        plt.xticks(rotation=45)
        plt.title("🚌 버스별 막차 시간 (분 단위)")
        plt.ylabel("시간 (분)")
        plt.tight_layout()
        plt.savefig("bus_last_times_plot.png")
        print("✅ 막차시간 시각화 저장 (bus_last_times_plot.png)")
    else:
        print("❌ 조건에 맞는 심야 버스가 없습니다.")

# ✅ 사용 예시
main("숙명여대", "응암역", walk_minutes=30, speed_level="2", time_str="23:00")
