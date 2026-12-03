from docagent.text import detect_language, normalize, tokenize


def test_arabic_normalisation_folds_variants():
    assert normalize("إجماليّ الفاتورة") == normalize("اجمالي الفاتوره")
    assert normalize("٤٢٥٠٠") == "42500"
    assert normalize("مستحـــق") == "مستحق"  # tatweel


def test_tokenize_strips_article_and_thousands_separator():
    toks = tokenize("الإجمالي المستحق 48,875.00 ريال")
    assert "اجمالي" in toks and "مستحق" in toks
    assert "48875.00" in toks


def test_tokenize_drops_stopwords():
    assert tokenize("What is the total of the invoice") == ["total", "invoice"]


def test_detect_language():
    assert detect_language("Payment is due within 30 days") == "en"
    assert detect_language("يستحق السداد خلال 30 يوماً") == "ar"
    assert detect_language("Invoice No / رقم الفاتورة") == "mixed"
