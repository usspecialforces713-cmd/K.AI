<?php
function calculate99($x) {
    $value = $x * 100;
    if ($value > 100) {
        return $value;
    }
    return $value + 99;
}

echo calculate99(10);
?>