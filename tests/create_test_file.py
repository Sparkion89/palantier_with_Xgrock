import os

# 파일이 저장될 경로 설정
DIRECTORY = "data/raw_documents"
FILENAME = "tesla_10k.pdf"
FILE_PATH = os.path.join(DIRECTORY, FILENAME)

def create_dummy_pdf():
    # 1. 디렉토리가 없으면 생성
    if not os.path.exists(DIRECTORY):
        os.makedirs(DIRECTORY)
        print(f"[Info] 디렉토리 생성 완료: {DIRECTORY}")

    # 2. 간단한 PDF 헤더와 내용을 가진 바이너리 데이터
    # (실제 PDF 리더로도 열리는 최소한의 구조입니다)
    pdf_content = (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 595 842]/Parent 2 0 R/Resources<<>>/Contents 4 0 R>>endobj\n"
        b"4 0 obj<</Length 22>>stream\n"
        b"BT /F1 24 Tf 100 700 Td (Tesla 10-K Dummy File) Tj ET\n"
        b"endstream\n"
        b"endobj\n"
        b"xref\n"
        b"0 5\n"
        b"0000000000 65535 f\n"
        b"0000000010 00000 n\n"
        b"0000000060 00000 n\n"
        b"0000000111 00000 n\n"
        b"0000000212 00000 n\n"
        b"trailer<</Size 5/Root 1 0 R>>\n"
        b"startxref\n"
        b"283\n"
        b"%%EOF\n"
    )

    # 3. 파일 쓰기
    with open(FILE_PATH, "wb") as f:
        f.write(pdf_content)
    
    print(f"[Success] 테스트 파일 생성됨: {FILE_PATH}")

if __name__ == "__main__":
    create_dummy_pdf()