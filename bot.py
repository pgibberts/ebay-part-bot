{
  "global_excludes": [
    "box only",
    "empty box",
    "broken",
    "for parts",
    "not working",
    "read description",
    "fan replacement",
    "replacement fan",
    "heatsink",
    "heat sink",
    "waterblock",
    "water block",
    "cooler only",
    "stock cooler",
    "cpu cooler",
    "cooling fan",
    "fan only",
    "wraith",
    "stealth",
    "spire",
    "prism",
    "laminar",
    "backplate",
    "bracket",
    "retention",
    "cable only",
    "dead",
    "untested",
    "as is",
    "no cpu",
    "no gpu",
    "no ram",
    "sticker",
    "badge",
    "manual"
  ],
  "categories": {
    "cpu": {
      "webhook_env": "WEBHOOK_CPU",
      "ebay_category_id": "164",
      "excludes": [
        "xeon",
        "opteron",
        "pentium",
        "celeron",
        "athlon",
        "phenom",
        "fx-",
        "lga 1155",
        "lga 1150",
        "lga 2011",
        "lga 1366",
        "lga 775",
        "am3",
        "am3+",
        "fm2",
        "i7-2",
        "i7-3",
        "i7-4",
        "i5-2",
        "i5-3",
        "i5-4",
        "i3-2",
        "i3-3",
        "i3-4",
        "motherboard combo",
        "cooler",
        "fan",
        "tray only"
      ],
      "searches": [
        {
          "label": "Ryzen 7 5700X3D / 5800X3D",
          "query": "(5700x3d,5800x3d)",
          "market_value": 180,
          "max_price": 155
        },
        {
          "label": "Ryzen 7 7800X3D / 9800X3D",
          "query": "(7800x3d,9800x3d)",
          "market_value": 340,
          "max_price": 295
        },
        {
          "label": "Ryzen 5 5600 / 5600X / 7600 / 7600X",
          "query": "ryzen (5600,5600x,7600,7600x)",
          "market_value": 100,
          "max_price": 82
        },
        {
          "label": "Intel i5-12600K / 13600K / 14600K",
          "query": "(12600k,13600k,14600k)",
          "market_value": 150,
          "max_price": 128
        },
        {
          "label": "Intel i7-12700K / 13700K / 14700K",
          "query": "(12700k,13700k,14700k)",
          "market_value": 210,
          "max_price": 180
        }
      ]
    },
    "gpu": {
      "webhook_env": "WEBHOOK_GPU",
      "ebay_category_id": "27386",
      "excludes": [
        "1060 3gb",
        "3gb",
        "1050",
        "1030",
        "980",
        "970",
        "960",
        "950",
        "780",
        "770",
        "760",
        "750",
        "rx 570",
        "rx 560",
        "rx 550",
        "rx 480",
        "rx 470",
        "rx 460",
        "r9 ",
        "r7 ",
        "hd ",
        "gt 7",
        "gt 10",
        "quadro",
        "tesla",
        "firepro",
        "mining",
        "cmp ",
        "laptop",
        "mxm",
        "shroud"
      ],
      "searches": [
        {
          "label": "GTX 1070 / 1080 / 1080 Ti",
          "query": "(\"gtx 1070\",\"gtx 1080\")",
          "market_value": 110,
          "max_price": 90
        },
        {
          "label": "RTX 2060 Super / 2070 / 2080",
          "query": "(\"rtx 2060\",\"rtx 2070\",\"rtx 2080\")",
          "market_value": 155,
          "max_price": 130
        },
        {
          "label": "RTX 3060 Ti / 3070 / 3080",
          "query": "(\"3060 ti\",\"rtx 3070\",\"rtx 3080\")",
          "market_value": 235,
          "max_price": 200
        },
        {
          "label": "RTX 4070 / 4070 Super / 4080",
          "query": "(\"rtx 4070\",\"rtx 4080\")",
          "market_value": 440,
          "max_price": 380
        },
        {
          "label": "RX 6600 XT / 6700 XT / 6800",
          "query": "(\"6600 xt\",\"6700 xt\",\"rx 6800\")",
          "market_value": 190,
          "max_price": 160
        },
        {
          "label": "RX 7700 XT / 7800 XT / 7900 GRE",
          "query": "(\"7700 xt\",\"7800 xt\",\"7900 gre\")",
          "market_value": 360,
          "max_price": 310
        }
      ]
    },
    "ssd": {
      "webhook_env": "WEBHOOK_SSD",
      "ebay_category_id": "175669",
      "excludes": [
        "120gb",
        "128gb",
        "240gb",
        "256gb",
        "500gb",
        "512gb",
        "enclosure",
        "adapter",
        "hdd",
        "hard drive",
        "2230",
        "2242",
        "sata"
      ],
      "searches": [
        {
          "label": "1TB NVMe M.2 SSD",
          "query": "1tb nvme ssd",
          "market_value": 55,
          "max_price": 44
        },
        {
          "label": "2TB NVMe M.2 SSD",
          "query": "2tb nvme ssd",
          "market_value": 100,
          "max_price": 82
        },
        {
          "label": "4TB NVMe M.2 SSD",
          "query": "4tb nvme ssd",
          "market_value": 200,
          "max_price": 168
        }
      ]
    },
    "ram": {
      "webhook_env": "WEBHOOK_RAM",
      "ebay_category_id": "170083",
      "excludes": [
        "ddr3",
        "ddr2",
        "sodimm",
        "so-dimm",
        "laptop",
        "ecc",
        "server",
        "registered",
        "4gb",
        "8gb",
        "16gb"
      ],
      "searches": [
        {
          "label": "32GB DDR4 Desktop RAM (2x16GB)",
          "query": "32gb ddr4 (3200,3600)",
          "market_value": 50,
          "max_price": 40
        },
        {
          "label": "32GB DDR5 Desktop RAM (2x16GB)",
          "query": "32gb ddr5 (5600,6000,6400)",
          "market_value": 80,
          "max_price": 66
        },
        {
          "label": "64GB DDR5 Desktop RAM (2x32GB)",
          "query": "64gb ddr5",
          "market_value": 155,
          "max_price": 130
        }
      ]
    },
    "psu": {
      "webhook_env": "WEBHOOK_PSU",
      "ebay_category_id": "42017",
      "excludes": [
        "400w",
        "450w",
        "500w",
        "550w",
        "600w",
        "650w",
        "dell",
        "hp",
        "lenovo",
        "proprietary",
        "server",
        "miner",
        "no cables"
      ],
      "searches": [
        {
          "label": "750W / 850W 80+ Gold Modular PSU",
          "query": "(750w,850w) gold modular psu",
          "market_value": 78,
          "max_price": 62
        },
        {
          "label": "1000W+ 80+ Gold/Platinum PSU",
          "query": "(1000w,1200w) gold modular psu",
          "market_value": 120,
          "max_price": 98
        }
      ]
    },
    "misc": {
      "webhook_env": "WEBHOOK_MISC",
      "ebay_category_id": "42014",
      "excludes": [
        "glass panel only",
        "side panel",
        "screws",
        "dust filter",
        "manual",
        "riser cable only"
      ],
      "searches": [
        {
          "label": "SFF / ITX Cases (NR200, FormD T1, Terra, A4-H2O, Meshroom)",
          "query": "(nr200,\"formd t1\",\"fractal terra\",\"a4-h2o\",\"meshroom s\")",
          "market_value": 95,
          "max_price": 76
        },
        {
          "label": "Premium Airflow Cases (Lian Li O11, Fractal North, Hyte Y60/Y70)",
          "query": "(\"o11 dynamic\",\"fractal north\",\"hyte y60\",\"hyte y70\")",
          "market_value": 100,
          "max_price": 80
        }
      ]
    }
  }
}
