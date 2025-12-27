import os
import yaml

# CDI 파일 경로
CDI_FILE = "/etc/cdi/nvidia.yaml"
OUTPUT_FILE = "nvidia_clean_final.yaml"

def force_clean_cdi():
    if not os.path.exists(CDI_FILE):
        print(f"❌ Error: {CDI_FILE} not found.")
        return

    try:
        with open(CDI_FILE, 'r') as f:
            data = yaml.safe_load(f)
    except Exception as e:
        print(f"❌ Failed to parse YAML: {e}")
        return

    if 'containerEdits' not in data or 'mounts' not in data['containerEdits']:
        print("✅ No mounts found to clean.")
        return

    original_count = len(data['containerEdits']['mounts'])
    valid_mounts = []
    
    print(f"🔍 Scanning {original_count} mount paths...")

    for mount in data['containerEdits']['mounts']:
        host_path = mount.get('hostPath', '')
        
        # [핵심] /usr/bin/ 경로에 있는 실행 파일(도구)들은 과감히 제외합니다.
        # AI 모델 실행에는 .so 라이브러리(/usr/lib)만 필수입니다.
        if host_path.startswith("/usr/bin/"):
            print(f"   ✂️  Removing optional tool: {host_path}")
            continue 

        # 나머지는 유지
        valid_mounts.append(mount)

    # 마운트 리스트 교체
    data['containerEdits']['mounts'] = valid_mounts
    
    removed_count = original_count - len(valid_mounts)
    print(f"✨ Cleanup complete. Forcefully removed {removed_count} binary tools.")

    # 저장
    with open(OUTPUT_FILE, 'w') as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
    
    print(f"💾 Saved to '{OUTPUT_FILE}'.")
    print(f"👉 Now run: sudo mv {OUTPUT_FILE} {CDI_FILE}")

if __name__ == "__main__":
    force_clean_cdi()