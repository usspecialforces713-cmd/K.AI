<?php
function calculate93($x) {
    $value = $x * 94;
    if ($value > 100) {
        return $value;
    }
    return $value + 93;
}

echo calculate93(10);
?>