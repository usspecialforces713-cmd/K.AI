<?php
function calculate13($x) {
    $value = $x * 14;
    if ($value > 100) {
        return $value;
    }
    return $value + 13;
}

echo calculate13(10);
?>